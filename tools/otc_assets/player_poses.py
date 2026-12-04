# SPDX-License-Identifier: GPL-3.0-only
"""Retarget Java player keyframes onto the standard Bedrock player bones."""

import math

from .animations import closest_cuboid_axes, sample_channel, unwrap_vectors
from .common import NS, read_json, record, rounded, write_json
from .models import geometry_transform3


DRIVE_CLIPS = ('drive_idle', 'drive_back', 'drive_didi', 'drive_didi_repeat', 'drive_didi_light')
FIRST_PERSON = ("query.is_first_person && !variable.is_using_vr && !query.is_in_ui && "
                "!query.is_item_equipped('main_hand') && !query.is_item_equipped('off_hand')")
THIRD_PERSON = "!query.is_first_person"
ZERO = [0, 0, 0]


def vector(tracks, channel, time):
    return sample_channel(tracks.get(channel), time, ZERO)


def offset(point, delta):
    return [a + b for a, b in zip(point, delta)]


def displacement(point, origin):
    return [a - b for a, b in zip(point, origin)]


def undo_rotation(point, rotation, pivot=ZERO):
    # Bedrock applies X, then Y, then Z. Undo the axes in reverse order.
    for axis in (2, 1, 0):
        step = ZERO.copy()
        step[axis] = -rotation[axis]
        point = geometry_transform3(point, step, pivot)
    return point


def rotate_axes(transform):
    axes = [transform(axis) for axis in ([1, 0, 0], [0, 1, 0], [0, 0, 1])]
    rotation, _ = closest_cuboid_axes([list(row) for row in zip(*axes)])
    return rotation


def times_for(*tracks):
    times = {0.0}
    for track in tracks:
        for name, channel in track.items():
            if name in ('position', 'rotation') and isinstance(channel, dict) and 'vector' not in channel:
                times.update(map(float, channel))
    return sorted(times)


def keyframes(times, transform, rotation=False):
    frames = {}
    previous = None
    for time in times:
        value = transform(time)
        if rotation and previous is not None:
            # Pick an equivalent Euler representation close to the preceding
            # knot so the spline does not take a full turn at an axis wrap.
            alternate = [value[0] + 180, 180 - value[1], value[2] + 180]
            candidates = [
                [angle + 360 * round((prior - angle) / 360) for angle, prior in zip(angles, previous)]
                for angles in (value, alternate)
            ]
            value = min(candidates, key=lambda angles: sum((a - b)**2 for a, b in zip(angles, previous)))
        frames[f'{time:g}'] = {'post': value, 'lerp_mode': 'catmullrom'}
        previous = value
    return frames


def bone_tracks(times, pose):
    poses = {time: pose(time) for time in times}
    return {
        'rotation': keyframes(times, lambda time: poses[time][0], rotation=True),
        'position': keyframes(times, lambda time: poses[time][1]),
    }


def player_limb_pose(original, rig, side, limb, seconds):
    """Fit a native rigid limb between the source's two rendered endpoints.

    The rigid limb follows the direction from the source shoulder/hip to its
    hand/foot. Its native length stays fixed.
    """
    upper = rig[f"{side}_{limb}"]
    lower = rig[f"{side}_{'hand' if limb == 'arm' else 'foot'}"]
    upper_channels = original["bones"].get(upper["name"], {})
    lower_channels = original["bones"].get(lower["name"], {})
    rotation = sample_channel(upper_channels.get("rotation"), seconds, [0]*3)
    position = sample_channel(upper_channels.get("position"), seconds, [0]*3)
    cube = upper["cubes"][0]
    top = [cube['origin'][0]+cube['size'][0]/2, cube['origin'][1]+cube['size'][1], 0]
    tip = [top[0], lower['cubes'][0]['origin'][1], 0]
    tip = geometry_transform3(tip, sample_channel(lower_channels.get("rotation"), seconds, [0]*3), lower['pivot'])
    tip = [a+b for a,b in zip(tip, sample_channel(lower_channels.get("position"), seconds, [0]*3))]
    direction = [a-b for a,b in zip(tip, top)]
    length = math.sqrt(sum(v*v for v in direction))
    # Minimal local swing of the downward limb axis toward its source tip.
    x, y, z = [v/length for v in direction]
    correction = [[1-x*x/(1-y), -x, -x*z/(1-y)],
                  [x, -y, z], [-x*z/(1-y), -z, 1-z*z/(1-y)]]
    axes = [geometry_transform3([correction[i][j] for i in range(3)], rotation) for j in range(3)]
    fitted, _ = closest_cuboid_axes([[axes[j][i] for j in range(3)] for i in range(3)])
    anchor = [a+b for a,b in zip(geometry_transform3(top, rotation, upper['pivot']), position)]
    return fitted, anchor



def retarget(original, rig, riding=False, first_person=False):
    source = original['bones']

    def tracks(name):
        return source.get(name, {})

    body, torso, head = tracks('body'), tracks('torso'), tracks('head')
    torso_pivot = rig['torso']['pivot']
    # Forge's rider renderer lowers the drawn player by this model-space
    # amount after canceling the GeckoLib origin. The seat stays where it is.
    rider_y = 16 * (1.501 - 1.8 + 4/16) if riding else 0

    def body_offset(anchor, time):
        shift = offset(vector(body, 'position', time), [0, rider_y, 0])
        scale = sample_channel(body.get('scale'), time, [1, 1, 1])
        return [delta + (point - pivot) * (factor - 1) for delta, point, pivot, factor
                in zip(shift, anchor, rig['body']['pivot'], scale)]

    def below_torso(rotation, anchor, native_anchor, time):
        torso_rotation = vector(torso, 'rotation', time)
        local_rotation = rotate_axes(lambda axis: undo_rotation(
            geometry_transform3(axis, rotation), torso_rotation))
        local_anchor = undo_rotation(displacement(anchor, vector(torso, 'position', time)),
                                     torso_rotation, torso_pivot)
        return local_rotation, displacement(local_anchor, native_anchor)

    def head_pose(time):
        anchor = offset(rig['head']['pivot'], vector(head, 'position', time))
        return below_torso(vector(head, 'rotation', time), anchor, rig['head']['pivot'], time)

    bones = {}
    if not first_person:
        bones['body'] = bone_tracks(times_for(body, torso), lambda time: (
            vector(torso, 'rotation', time),
            offset(vector(torso, 'position', time), body_offset(torso_pivot, time))))
        if head or torso:
            bones['head'] = bone_tracks(times_for(head, torso), head_pose)

    def limb_pose(side, limb, native_pivot, time):
        rotation, anchor = player_limb_pose(original, rig, side, limb, time)
        if limb == 'leg':
            # Player legs are parented to root, alongside the animated body.
            return rotation, offset(displacement(anchor, native_pivot), body_offset(native_pivot, time))
        local_rotation, position = below_torso(rotation, anchor, native_pivot, time)
        # Keep the top of the rigid arm at the original shoulder when its
        # native pivot is lower and closer to the middle than the shoulder.
        relative_top = [-1 if side == 'right' else 1, 2, 0]
        return local_rotation, displacement(position, geometry_transform3(relative_top, local_rotation))

    def view_arm_pose(side, time):
        rotation, anchor = player_limb_pose(original, rig, side, 'arm', time)
        initial_rotation, initial_anchor = player_limb_pose(original, rig, side, 'arm', 0)
        sign = -1 if side == 'right' else 1
        view_rotation = [95, sign * 45, -sign * 115]
        view_position = [-sign * 13.5, -10, 12]
        relative_top = [sign, 2, 0]

        def in_view(direction):
            return geometry_transform3(undo_rotation(direction, initial_rotation), view_rotation)

        angles = rotate_axes(lambda axis: in_view(geometry_transform3(axis, rotation)))
        top_shift = displacement(geometry_transform3(relative_top, view_rotation),
                                 geometry_transform3(relative_top, angles))
        return angles, offset(offset(view_position, in_view(displacement(anchor, initial_anchor))), top_shift)

    for side, sign in (('right', -1), ('left', 1)):
        arm, hand = tracks(side + '_arm'), tracks(side + '_hand')
        if first_person:
            bones[side + 'Arm'] = bone_tracks(times_for(arm, hand), lambda t: view_arm_pose(side, t))
            continue
        bones[side + 'Arm'] = bone_tracks(times_for(arm, hand, torso),
                                         lambda t: limb_pose(side, 'arm', [sign * 5, 22, 0], t))
        leg, foot = tracks(side + '_leg'), tracks(side + '_foot')
        bones[side + 'Leg'] = bone_tracks(times_for(leg, foot, body),
                                         lambda t: limb_pose(side, 'leg', [sign * 1.9, 12, 0], t))
    return rounded(bones)


def write_player_animations(ctx, source_name, destination_name, build_clips):
    source = ctx.assets / 'animations' / f'{source_name}.animation.json'
    rig_source = ctx.assets / 'geo/drive_idle.geo.json'
    rig = {bone['name']: bone for bone in read_json(rig_source)['minecraft:geometry'][0]['bones']}
    originals = unwrap_vectors(read_json(source)['animations'])
    clips = build_clips(originals, rig)
    destination = ctx.rp / 'animations' / f'{destination_name}.animation.json'
    write_json(destination, {'format_version': '1.8.0', 'animations': {
        f'animation.{NS}.player.{name}': clip for name, clip in clips.items()
    }})
    record(ctx, source, destination, 'Original keyframe times retargeted onto standard player bones with Catmull-Rom interpolation')
    record(ctx, rig_source, destination, 'Original player pivots and lower-limb endpoints')


def action_clip(original, bones, weight, loop, override=True):
    return {'animation_length': original['animation_length'], 'loop': loop,
            'blend_weight': weight, 'override_previous_animation': override, 'bones': bones}


def make_player_handwashing_animation(ctx):
    def clips(originals, rig):
        original = originals['player_wash']
        return {
            'handwash': action_clip(original, retarget(original, rig), THIRD_PERSON, True),
            'handwash_first_person': action_clip(original, retarget(original, rig, first_person=True), FIRST_PERSON, True),
            'handwash_stop': {'animation_length': 0.05},
        }

    write_player_animations(ctx, 'player_wash', 'handwashing_player', clips)


def make_player_chair_clap_animation(ctx):
    def clips(originals, rig):
        idle, clap = originals['player_sit'], originals['player_sit&clap']
        return {
            'chair_idle': action_clip(idle, retarget(idle, rig), THIRD_PERSON, True),
            'chair_clap': action_clip(clap, retarget(clap, rig), THIRD_PERSON, False),
            'chair_clap_first_person': action_clip(clap, retarget(clap, rig, first_person=True), FIRST_PERSON, False),
            'chair_clap_stop': {'animation_length': 0.05},
            'chair_idle_stop': {'animation_length': 0.05},
        }

    write_player_animations(ctx, 'player', 'chair_clap_player', clips)


def make_player_drive_animation(ctx):
    def clips(originals, rig):
        animations = {'drive_stop': {'animation_length': 0.05}}
        for name in DRIVE_CLIPS:
            original = originals[name]
            bones = retarget(original, rig, riding=True)
            head_rotation = bones['head'].pop('rotation')
            loop = True if name in ('drive_idle', 'drive_back') else 'hold_on_last_frame'
            for side, slot in (('right', 'main_hand'), ('left', 'off_hand')):
                # Do not replace the pose of a hand occupied by an item.
                arm = side + 'Arm'
                weight = f"{THIRD_PERSON} && !query.is_item_equipped('{slot}')"
                animations[f'{name}.{side}_arm'] = action_clip(original, {arm: bones.pop(arm)}, weight, loop)
            # Keep the player free to look around while the source adds nods/turns.
            animations[f'{name}.look'] = action_clip(
                original, {'head': {'rotation': head_rotation}}, THIRD_PERSON, loop, override=False)
            animations[name] = action_clip(original, bones, THIRD_PERSON, loop)
        return animations

    write_player_animations(ctx, 'drive', 'motorcycle_rider', clips)
