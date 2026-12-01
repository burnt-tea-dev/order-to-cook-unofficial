# SPDX-License-Identifier: GPL-3.0-only
"""Source animation sampling, pose baking and entity clips."""

import math
import re

from .common import NS, read_json, record, rounded, sid, write_json


def sample_number(value, seconds):
    """Evaluate only the single numeric sine channel present in the source."""
    if isinstance(value, (int, float)):
        return float(value)
    match = re.fullmatch(r"math\.sin\(query\.anim_time\s*\*\s*([\d.]+)\)\s*\*\s*([\d.]+)", value)
    if not match:
        raise ValueError(f"Unsupported baked animation expression: {value!r}")
    return math.sin(math.radians(seconds*float(match.group(1))))*float(match.group(2))


def easing_fraction(kind, fraction, args=()):
    """GeckoLib 4 curves used by the pinned source, including easingArgs.

    Verified against core/animation/EasingType.java at GeckoLib 4.8.3
    e81962eefd04e0cab90445d3df37b477d2767ffd (same blob in 4.8.4).
    In particular its elastic/bounce are not the usual easings.net formulas.
    """
    t = max(0.0, min(1.0, fraction))
    if t == 1 or kind in (None, "linear", "none"):
        return t
    if kind == "step":
        steps = int(args[0]) if args else 2
        if steps < 2:
            raise ValueError("GeckoLib step easing requires at least two steps")
        # Source step() has a strict upper shortcut, then a binary interval
        # search. In the default two-step case, .5 stays in interval zero.
        length = 1/steps
        if t > (steps-1)*length:
            return (steps-1)*length
        left, right = 0, steps-1
        while right-left != 1:
            middle = left+(right-left)//2
            if t >= middle*length:
                left = middle
            else:
                right = middle
        return left*length
    def elastic(value):
        amount = args[0] if args else 1
        return 1-math.cos(value*math.pi/2)**3*math.cos(value*amount*math.pi)
    def bounce(value):
        amount = args[0] if args else 0.5
        return min(121/16*value**2,
                   121/4*amount*(value-6/11)**2+1-amount,
                   121*amount**2*(value-9/11)**2+1-amount**2,
                   484*amount**3*(value-10.5/11)**2+1-amount**3)
    for family, curve in (("Elastic", elastic), ("Bounce", bounce)):
        if kind == "easeIn"+family:
            return curve(t)
        if kind == "easeOut"+family:
            return 1-curve(1-t)
        if kind == "easeInOut"+family:
            return curve(t*2)/2 if t < 0.5 else 1-curve((1-t)*2)/2
    raise ValueError(f"Unsupported source easing: {kind!r}")


def sample_channel(channel, seconds, default):
    """Sample source vectors, honoring the destination keyframe's easing."""
    if channel is None:
        return list(default)
    if isinstance(channel, dict) and "vector" in channel:
        channel = channel["vector"]
    if isinstance(channel, dict) and "post" in channel:
        # The player clips' constant leg keyframes use GeckoLib post wrappers.
        channel = channel["post"]
    if isinstance(channel, (list, int, float)):
        vector = channel if isinstance(channel, list) else [channel]*3
        return [sample_number(value, seconds) for value in vector]
    keys = sorted((float(time), value) for time, value in channel.items())
    if not keys:
        return list(default)
    for index, (time, value) in enumerate(keys):
        if seconds <= time:
            if index == 0:
                return sample_channel(value, seconds, default)
            previous_time, previous = keys[index-1]
            fraction = (seconds-previous_time)/(time-previous_time)
            if isinstance(value, dict):
                fraction = easing_fraction(value.get("easing"), fraction, value.get("easingArgs", ()))
            a = sample_channel(previous, seconds, default)
            b = sample_channel(value, seconds, default)
            return [x+(y-x)*fraction for x, y in zip(a, b)]
    return sample_channel(keys[-1][1], seconds, default)


def closest_cuboid_axes(matrix):
    """Polar rotation of a positive-scale affine matrix, without dependencies.

    Static Bedrock cubes cannot contain a shear. R * diag(R^T * M) preserves
    the closest rigid axes and their scale; only off-diagonal shear remains.
    """
    rotation = [row[:] for row in matrix]
    for _ in range(16):
        a,b,c = rotation
        cofactors = [[b[1]*c[2]-b[2]*c[1], b[2]*c[0]-b[0]*c[2], b[0]*c[1]-b[1]*c[0]],
                     [a[2]*c[1]-a[1]*c[2], a[0]*c[2]-a[2]*c[0], a[1]*c[0]-a[0]*c[1]],
                     [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]]
        determinant = sum(a[i]*cofactors[0][i] for i in range(3))
        updated = [[(rotation[i][j]+cofactors[i][j]/determinant)/2 for j in range(3)] for i in range(3)]
        error = max(abs(updated[i][j]-rotation[i][j]) for i in range(3) for j in range(3))
        rotation = updated
        if error < 1e-12:
            break
    scale = [sum(rotation[k][i]*matrix[k][i] for k in range(3)) for i in range(3)]
    y = math.asin(max(-1.0,min(1.0,-rotation[2][0])))
    if abs(math.cos(y)) > 1e-8:
        x = math.atan2(rotation[2][1],rotation[2][2])
        z = math.atan2(rotation[1][0],rotation[0][0])
    else:
        x = 0
        z = math.atan2(-rotation[0][1],rotation[1][1])
    return [math.degrees(value) for value in (-x,y,-z)], scale


def unwrap_vectors(value):
    if isinstance(value, dict):
        if "vector" in value:
            return unwrap_vectors(value["vector"])
        return {key: unwrap_vectors(item) for key, item in value.items() if key not in ("easing", "easingArgs")}
    if isinstance(value, list):
        return [unwrap_vectors(x) for x in value]
    return value


def convert_animations(ctx):
    names = {}
    # Equipment and retargeted player clips have their own generation paths.
    # Only the native customer and stage-zero plate actors use these imports.
    for filename in ("food_plate_placed.animation.json", "npc.animation.json", "npc.transition.animation.json"):
        source = ctx.assets / "animations" / filename
        family = source.name.replace(".animation.json", "").replace(".", "_")
        result = {"format_version": "1.8.0", "animations": {}}
        for name, body in read_json(source)["animations"].items():
            identifier = f"animation.{NS}.{family}.{sid(name)}"
            names[(family, name)] = identifier
            body = unwrap_vectors(body)
            # Java's easing extensions do not exist in Bedrock. The key poses
            # and durations remain exact; native interpolation is used between.
            body.pop("particle_effects", None)  # upstream's effect '3' has no declared particle asset
            if family == "npc_transition":
                # Seek to the authoritative action phase when an actor enters
                # view/reloads. Otherwise Bedrock restarts a six-second eating
                # clip although the server may remove the actor a moment later.
                length = body["animation_length"]
                body["anim_time_update"] = (f"math.min({length}, math.max(q.anim_time + q.delta_time, "
                                            f"q.property('{NS}:action_elapsed')))")
                body["loop"] = "hold_on_last_frame"
            elif family == "npc":
                # The idle controller changes variant only at the source clip's
                # end. State time also restarts a repeated selection without an
                # animationless reset frame exposing the standing bind pose.
                body["anim_time_update"] = "q.state_time"
                body["loop"] = True
            elif family == "food_plate_placed":
                body["anim_time_update"] = (f"math.min(0.5, math.max(q.anim_time + q.delta_time, "
                                            f"q.property('{NS}:placement_age')))")
            result["animations"][identifier] = body
        dest = ctx.rp / "animations" / source.name
        write_json(dest, result)
        record(ctx, source, dest, "GeckoLib vector wrapper/identifier normalization; native interpolation")
    return names
