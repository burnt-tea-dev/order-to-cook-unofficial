# SPDX-License-Identifier: GPL-3.0-only
"""Source animation sampling, pose baking and entity clips."""

import copy
import math
import re

from .common import NS, read_json, record, rounded, sid, write_json
from .models import geometry_transform3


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


def preserve_scaled_descendants(original, baked, clip, seconds):
    """Correct inherited scale after rotations using each cube's full affine.

    This keeps rotated door dimensions and translations faithful instead of
    applying a parent's Z squash in the child's already-rotated axes. Per-axis
    deformation is exact for orthogonal transformed cubes; remaining shear is
    approximated by the closest cuboid and measured in the validation report.
    """
    source = {bone["name"]: bone for bone in original["minecraft:geometry"][0]["bones"]}
    target = {bone["name"]: bone for bone in baked["minecraft:geometry"][0]["bones"]}
    channels = {}
    for name,bone in source.items():
        tracks = clip.get("bones", {}).get(name,{})
        channels[name] = (sample_channel(tracks.get("position"),seconds,[0]*3),
                          sample_channel(tracks.get("scale"),seconds,[1]*3),
                          [a+b for a,b in zip(bone.get("rotation",[0]*3),sample_channel(tracks.get("rotation"),seconds,[0]*3))])
    for name,bone in source.items():
        chain = [name]
        while "parent" in source[chain[-1]]:
            chain.append(source[chain[-1]]["parent"])
        if not any(max(channels[key][1])-min(channels[key][1]) > 1e-7 for key in chain):
            continue
        for cube,output in zip(bone.get("cubes",[]),target[name].get("cubes",[])):
            def converted(point):
                point = geometry_transform3(point,cube.get("rotation",[0]*3),cube.get("pivot",[0]*3))
                for key in chain:
                    position,scale,rotation = channels[key]; pivot = source[key]["pivot"]
                    point = [pivot[i]+(point[i]-pivot[i])*scale[i] for i in range(3)]
                    point = geometry_transform3(point,rotation,pivot)
                    point = [a+b for a,b in zip(point,position)]
                # Express exact world vertices in the baked bone's rigid frame.
                for key in reversed(chain):
                    node = target[key]
                    for axis in (2,1,0):
                        inverse = [0]*3; inverse[axis] = -node.get("rotation",[0]*3)[axis]
                        point = geometry_transform3(point,inverse,node["pivot"])
                return point
            center = [a+b/2 for a,b in zip(cube["origin"],cube["size"])]
            transformed = converted(center)
            axes = []
            for axis in range(3):
                endpoint = center[:]; endpoint[axis] += 1
                axes.append([a-b for a,b in zip(converted(endpoint),transformed)])
            rotation,scale = closest_cuboid_axes([[axes[j][i] for j in range(3)] for i in range(3)])
            size = [a*b for a,b in zip(cube["size"],scale)]
            output.update({"origin":[a-b/2 for a,b in zip(transformed,size)],"size":size,
                           "pivot":transformed,"rotation":rotation})


def bake_pose(g, clip, seconds, identifier):
    """Bake source bone motion, including per-axis squash/stretch.

    Static cuboids retain dimensions, UVs, pivots and the source rotations.
    Nonuniform scales are applied to the complete descendant subtree; local
    translations inherit their ancestor scales. The full source affine then
    corrects rotated descendants to the closest cuboid. Only residual shear,
    which static cuboid geometry cannot encode, remains approximate. No texture
    pixels are redrawn.
    """
    result = copy.deepcopy(g)
    entry = result["minecraft:geometry"][0]
    entry["description"]["identifier"] = identifier
    bones = entry["bones"]
    by_name = {bone["name"]: bone for bone in bones}

    def under(bone, ancestor):
        while True:
            if bone["name"] == ancestor:
                return True
            if "parent" not in bone:
                return False
            bone = by_name[bone["parent"]]

    inherited_scales = {}
    for bone in bones:
        channels = clip.get("bones", {}).get(bone["name"], {})
        rotation = sample_channel(channels.get("rotation"), seconds, [0, 0, 0])
        bone["rotation"] = [a+b for a, b in zip(bone.get("rotation", [0, 0, 0]), rotation)]
        position = sample_channel(channels.get("position"), seconds, [0, 0, 0])
        scale = sample_channel(channels.get("scale"), seconds, [1, 1, 1])
        inherited = inherited_scales.get(bone.get("parent"), [1, 1, 1])
        position = [a*b for a, b in zip(position, inherited)]
        inherited_scales[bone["name"]] = [a*b for a, b in zip(scale, inherited)]
        pivot = list(bone["pivot"])
        for child in bones:
            if not under(child, bone["name"]):
                continue
            child["pivot"] = [pivot[i]+(child["pivot"][i]-pivot[i])*scale[i]+position[i] for i in range(3)]
            if max(scale) <= 0.00001:
                child["cubes"] = []
            for cube in child.get("cubes", []):
                cube["origin"] = [pivot[i]+(cube["origin"][i]-pivot[i])*scale[i]+position[i] for i in range(3)]
                cube["size"] = [size*factor for size, factor in zip(cube["size"], scale)]
                if "pivot" in cube:
                    cube["pivot"] = [pivot[i]+(cube["pivot"][i]-pivot[i])*scale[i]+position[i] for i in range(3)]
    preserve_scaled_descendants(g, result, clip, seconds)
    return rounded(result)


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
    # Other GeckoLib clips are inputs to sampled blocks or retargeted players.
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
