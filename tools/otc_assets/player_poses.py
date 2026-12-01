# SPDX-License-Identifier: GPL-3.0-only
"""Player action poses and local segmented rig sources."""

import copy
import math
from pathlib import Path

from .animations import closest_cuboid_axes, sample_channel, unwrap_vectors
from .common import NS, ROOT, read_json, record, rounded, write_json
from .fridge import uv_crop_y
from .models import GEOMETRY_VERSION, geometry_transform3, normalize_geo


def player_limb_pose(original, rig, side, limb, seconds):
    """Fit a native rigid limb between the source's two rendered endpoints.

    This preserves the endpoints, not the source elbow/knee or skin deformation.
    Lower-segment rotation and translation must participate: copying only the
    upper segment discards the forearm/foot movement.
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
    return fitted, anchor, length/12


def player_action_times(original, duration, period=None):
    """Keep source knots alongside tick samples, including non-looping ends."""
    times = {tick/20 for tick in range(round(duration*20)+1)}
    cycles = range(math.ceil(duration/period)+1) if period else (0,)
    for channels in original['bones'].values():
        for channel in channels.values():
            if isinstance(channel, dict):
                for time in map(float, channel):
                    for cycle in cycles:
                        point = time + cycle*(period or 0)
                        if 0 <= point <= duration:
                            times.add(point)
    return sorted(times)


def _split_native_limb_cube(cube, height, mirror=False):
    """Cut a selected native box without changing its exterior texel mapping."""
    x, y, z = cube['size']
    u, v = cube['uv']
    faces = {
        'east': {'uv': [u, v+z], 'uv_size': [z, y]},
        'north': {'uv': [u+z, v+z], 'uv_size': [x, y]},
        'west': {'uv': [u+z+x, v+z], 'uv_size': [z, y]},
        'south': {'uv': [u+2*z+x, v+z], 'uv_size': [x, y]},
        'up': {'uv': [u+z, v], 'uv_size': [x, z]},
        'down': {'uv': [u+z+x, v+z], 'uv_size': [x, -z]}}
    # Bake the selected native box mirror into explicit physical face UVs.
    # A child bone must not silently lose its parent's cube-local UV flag.
    if cube.get('mirror', mirror):
        reflected = {}
        for name, face in faces.items():
            target = {'east': 'west', 'west': 'east'}.get(name, name)
            reflected[target] = {'uv': [face['uv'][0]+face['uv_size'][0], face['uv'][1]],
                                 'uv_size': [-face['uv_size'][0], face['uv_size'][1]]}
        faces = reflected
    # Splitting two inflated cubes would overlap at the seam and stretch each
    # half's texels. Bake inflation first, then crop the physical exterior.
    inflated = copy.deepcopy(cube)
    inflated.pop('mirror', None)
    inflate = inflated.pop('inflate', 0)
    inflated['origin'] = [value-inflate for value in cube['origin']]
    inflated['size'] = [value+2*inflate for value in cube['size']]
    bottom = inflated['origin'][1]
    top = bottom + inflated['size'][1]
    halves = []
    for low, high in ((height, top), (bottom, height)):
        half = copy.deepcopy(inflated)
        half['origin'][1] = low
        half['size'][1] = high-low
        half['uv'] = {face: uv_crop_y(uv, top, bottom, high, low)
                      if face not in ('up', 'down') else copy.deepcopy(uv)
                      for face, uv in faces.items()}
        halves.append(half)
    return halves


def native_player_variants(classic, legacy_mobs):
    """Select the two explicit Mojang inputs without inventing inheritance."""
    entries = classic.get('minecraft:geometry', [])
    if len(entries) != 1 or entries[0].get('description', {}).get('identifier') != 'geometry.humanoid.custom':
        raise ValueError('Classic input must explicitly define geometry.humanoid.custom')
    identifier = 'geometry.humanoid.customSlim'
    if legacy_mobs.get('format_version') != '1.8.0' or identifier not in legacy_mobs:
        raise ValueError('Slim input must contain the standalone legacy geometry.humanoid.customSlim')
    selected = legacy_mobs[identifier]
    description = {'identifier': identifier}
    for key in ('visible_bounds_width', 'visible_bounds_height', 'visible_bounds_offset'):
        if key in selected:
            description[key] = copy.deepcopy(selected[key])
    for old, new in (('texturewidth', 'texture_width'), ('textureheight', 'texture_height')):
        if old in selected:
            description[new] = selected[old]
    slim = {'format_version': GEOMETRY_VERSION, 'minecraft:geometry': [
        {'description': description, 'bones': copy.deepcopy(selected['bones'])}]}
    return {'classic': copy.deepcopy(classic), 'slim': slim}


def player_segment_frame_offset(source_rig, native_rig, side, limb):
    """Translate the selected native mesh frame into its author mesh frame.

    Use the real uninflated skin top, not the shoulder pivot: native Slim's
    shoulder and mesh are both 0.5px lower, while its author shoulder also has
    a different X pivot. Those are two separate coordinate corrections.
    """
    source = source_rig[f'{side}_{limb.lower()}']['cubes'][0]
    target = native_rig[side+limb]['cubes'][0]
    return rounded([source['origin'][axis]+source['size'][axis]*fraction
            -target['origin'][axis]-target['size'][axis]*fraction
            for axis, fraction in enumerate((.5, 1, .5))])


def segmented_player_geometry(native, source_rig, identifier):
    """Native controls with independent elbows/knees.

    The caller explicitly selects matching native and author source variants.
    This does not detect or select a client's actual skin.
    The riding exporter and the local action prototype share this source.
    """
    result = copy.deepcopy(native)
    entry = result['minecraft:geometry'][0]
    entry['description'].update(identifier=identifier, texture_width=64, texture_height=64)
    bones = {bone['name']: bone for bone in entry['bones']}
    additions = []
    for side in ('right', 'left'):
        # Neutral wrappers preserve the native arm/skin/item route in TP.
        # FP needs an independent camera frame and source body transform per
        # arm: moving the common root cannot represent two calibrated views.
        view = f'ordertocook_{side}_arm_view'
        action_body = f'ordertocook_{side}_arm_body'
        additions.extend([{'name': view, 'parent': 'body', 'pivot': [0, 0, 0]},
                          {'name': action_body, 'parent': view, 'pivot': list(source_rig['body']['pivot'])}])
        bones[side+'Arm']['parent'] = action_body
        for limb, overlay, joint, source_lower in (('Arm', 'Sleeve', 'forearm', 'hand'), ('Leg', 'Pants', 'shin', 'foot')):
            lower = f'ordertocook_{side}_{joint}'
            delta = player_segment_frame_offset(source_rig, bones, side, limb)
            pivot = [a-b for a,b in zip(source_rig[side+'_'+source_lower]['pivot'], delta)]
            height = pivot[1]
            for name, target in ((side+limb, lower), (side+overlay, lower+'_'+overlay.lower())):
                bone = bones[name]
                halves = [_split_native_limb_cube(cube, height, bone.get('mirror', False)) for cube in bone['cubes']]
                bone.pop('mirror', None)  # Now represented by each explicit face UV.
                bone['cubes'] = [pair[0] for pair in halves]
                additions.append({'name': target, 'parent': name, 'pivot': list(pivot),
                                  'cubes': [pair[1] for pair in halves]})
            if limb == 'Arm':
                # Keep the original Item name/pivot/locators and default route;
                # a new neutral parent is inert until its own elbow bends.
                bones[side+'Item']['parent'] = lower
    entry['bones'].extend(additions)
    return rounded(result)


def _player_bone_below_torso(channels, pivot, native_pivot, torso, torso_pivot, seconds, frame_offset=(0, 0, 0)):
    """Retarget a source body sibling under the native torso (selected clips)."""
    rotation = sample_channel(channels.get('rotation'), seconds, [0]*3)
    position = sample_channel(channels.get('position'), seconds, [0]*3)
    torso_position = sample_channel(torso.get('position'), seconds, [0]*3)
    inverse_torso = [-v for v in sample_channel(torso.get('rotation'), seconds, [0]*3)]
    # Selected clips use one torso axis at a time (including drive_back's Y).
    # Negating that axis is exact; this is not a general inverse Euler codec.
    axes = [geometry_transform3(geometry_transform3([int(i == j) for i in range(3)], rotation), inverse_torso) for j in range(3)]
    angles, _ = closest_cuboid_axes([[axes[j][i] for j in range(3)] for i in range(3)])
    source_anchor = [a+b for a,b in zip(native_pivot, frame_offset)]
    anchor = [a+b-c for a,b,c in zip(geometry_transform3(source_anchor, rotation, pivot), position, torso_position)]
    anchor = geometry_transform3(anchor, inverse_torso, torso_pivot)
    return angles, [a-b for a,b in zip(anchor, native_pivot)]


def segmented_player_action_pose(original, source_rig, native, duration, period=None):
    """Prototype model-local matrices; no camera calibration or selector."""
    native_rig = {bone['name']: bone for bone in native['minecraft:geometry'][0]['bones']}
    source = original['bones']
    scale = sample_channel(source.get('body', {}).get('scale'), 0, [1]*3)
    position = sample_channel(source.get('body', {}).get('position'), 0, [0]*3)
    torso = source.get('torso', {})
    bones = {'root': {'scale': scale, 'position': [a+p*(1-s) for a,p,s in zip(position, source_rig['body']['pivot'], scale)]},
             'waist': {'rotation': [0]*3}, 'body': copy.deepcopy(torso)}
    for side in ('right', 'left'):
        for suffix in ('view', 'body'):
            bones[f'ordertocook_{side}_arm_{suffix}'] = {'rotation': [0]*3, 'position': [0]*3, 'scale': [1]*3}
    targets = [('head', 'head')]
    for side in ('right', 'left'):
        targets.append((side+'_arm', side+'Arm'))
    for old, new in targets:
        frame_offset = (player_segment_frame_offset(source_rig, native_rig, old.split('_')[0], 'Arm')
                        if old.endswith('_arm') else [0]*3)
        channels = {'rotation': {}, 'position': {}, 'scale': [1]*3}
        for time in player_action_times(original, duration, period):
            seconds = time % period if period else time
            angles, offset = _player_bone_below_torso(source.get(old, {}), source_rig[old]['pivot'],
                native_rig[new]['pivot'], torso, source_rig['torso']['pivot'], seconds, frame_offset)
            channels['rotation'][f'{time:g}'] = angles
            channels['position'][f'{time:g}'] = offset
        bones[new] = channels
    for side in ('right', 'left'):
        # Move the native leg's whole coordinate frame by 0.1px, keeping both
        # segments' matrices rather than fitting one rigid hip-to-foot chord.
        delta = [a-b for a,b in zip(source_rig[side+'_leg']['pivot'], native_rig[side+'Leg']['pivot'])]
        leg = copy.deepcopy(source.get(side+'_leg', {}))
        leg['position'] = {f'{time:g}': [a+b for a,b in zip(
            sample_channel(source.get(side+'_leg', {}).get('position'), time % period if period else time, [0]*3), delta)]
            for time in player_action_times(original, duration, period)}
        leg['scale'] = [1]*3
        bones[side+'Leg'] = leg
        for joint, suffix, lower in (('forearm', 'sleeve', 'hand'), ('shin', 'pants', 'foot')):
            name = f'ordertocook_{side}_{joint}'
            channels = copy.deepcopy(source.get(side+'_'+lower, {}))
            bones[name] = channels
            bones[name+'_'+suffix] = copy.deepcopy(channels)
    return rounded(bones)


def segmented_player_first_person_pose(original, source_rig, native, duration, camera_frames, period=None):
    """Project two genuinely segmented arms into explicit model-space views.

    Frames are selected by the effective player owner, in pixels and the same
    JSON rotation axes as geometry_transform3. This function does not guess a
    native skin, a camera basis or Java-to-Bedrock renderer calibration.
    """
    native_rig = {bone['name']: bone for bone in native['minecraft:geometry'][0]['bones']}
    neutral = {'rotation': [0]*3, 'position': [0]*3, 'scale': [1]*3}
    bones = {name: copy.deepcopy(neutral) for name in ('root', 'waist', 'body')}
    for side in ('right', 'left'):
        view = f'ordertocook_{side}_arm_view'
        action_body = f'ordertocook_{side}_arm_body'
        bones[view] = copy.deepcopy(camera_frames[side])
        bones[action_body] = copy.deepcopy(original['bones'].get('body', {}))
        channels = {'rotation': {}, 'position': {}, 'scale': [1]*3}
        frame_offset = player_segment_frame_offset(source_rig, native_rig, side, 'Arm')
        for time in player_action_times(original, duration, period):
            seconds = time % period if period else time
            angles, offset = _player_bone_below_torso(original['bones'].get(side+'_arm', {}),
                source_rig[side+'_arm']['pivot'], native_rig[side+'Arm']['pivot'], {},
                source_rig['torso']['pivot'], seconds, frame_offset)
            channels['rotation'][f'{time:g}'] = angles
            channels['position'][f'{time:g}'] = offset
        bones[side+'Arm'] = channels
        lower = copy.deepcopy(original['bones'].get(side+'_hand', {}))
        bones[f'ordertocook_{side}_forearm'] = lower
        bones[f'ordertocook_{side}_forearm_sleeve'] = copy.deepcopy(lower)
    return rounded(bones)


def make_segmented_player_source(ctx, natives, camera_frames):
    """Write local model/pose references, never an installed player or pack."""
    if not isinstance(camera_frames, dict) or set(camera_frames) != {'right', 'left'}:
        raise ValueError('Camera frames need explicit right and left views')
    for frame in camera_frames.values():
        if (not isinstance(frame, dict) or set(frame) != {'rotation', 'position'}
                or any(not isinstance(vector, list) or len(vector) != 3
                       or any(type(value) not in (int, float) or not math.isfinite(value) for value in vector)
                       for vector in frame.values())):
            raise ValueError('Each camera view needs finite three-number rotation and pixel position vectors')
    actions = [('handwash', 'player_wash', 'player_wash', 4, 2),
               ('chair_idle', 'player', 'player_sit', 4.5, None),
               ('chair_clap', 'player', 'player_sit&clap', 3, None)]
    contract = {'schema': 1, 'status': 'prototype_no_selector', 'variants': {}, 'part_visibility': {}}
    for variant, filename in (('classic', 'drive_idle'), ('slim', 'drive_idle_alex')):
        native = natives[variant]
        native_rig = {bone['name']: bone for bone in native['minecraft:geometry'][0]['bones']}
        source_path = ctx.assets / f'geo/{filename}.geo.json'
        rig = {bone['name']: bone for bone in read_json(source_path)['minecraft:geometry'][0]['bones']}
        model = segmented_player_geometry(native, rig, f'geometry.{NS}.prototype.segmented_{variant}')
        clips = {}
        for short, family, name, duration, period in actions:
            original = unwrap_vectors(read_json(ctx.assets / f'animations/{family}.animation.json')['animations'][name])
            poses = {'third_person': segmented_player_action_pose(original, rig, model, duration, period),
                     'first_person': segmented_player_first_person_pose(original, rig, model, duration, camera_frames, period)}
            for view, bones in poses.items():
                identifier = f'animation.{NS}.prototype.{variant}.{short}.{view}'
                clips[identifier] = {'animation_length': duration, 'loop': False, 'bones': bones}
        additions = {bone['name'] for bone in model['minecraft:geometry'][0]['bones']} - native_rig.keys()
        clips[f'animation.{NS}.prototype.{variant}.reset'] = {'animation_length': .05,
            'bones': {name: {'rotation': [0]*3, 'position': [0]*3, 'scale': [1]*3} for name in sorted(additions)}}
        geometry_file, animation_file = f'{variant}.geometry.json', f'{variant}.poses.json'
        write_json(ctx.out / geometry_file, model)
        write_json(ctx.out / animation_file, {'format_version': '1.8.0', 'animations': clips})
        contract['variants'][variant] = {'geometry': geometry_file, 'poses': animation_file,
            'source_rig': str(source_path.relative_to(ctx.source)),
            'native_geometry': native['minecraft:geometry'][0]['description']['identifier'],
            'native_inheritance': [],
            'source_frame_offsets': {side+limb: player_segment_frame_offset(rig, native_rig, side, limb)
                for side in ('right', 'left') for limb in ('Arm', 'Leg')}}
    for side in ('right', 'left'):
        for joint, parent, overlay in (('forearm', 'Arm', 'Sleeve'), ('shin', 'Leg', 'Pants')):
            contract['part_visibility'][f'ordertocook_{side}_{joint}'] = side+parent
            contract['part_visibility'][f'ordertocook_{side}_{joint}_{overlay.lower()}'] = side+overlay
    write_json(ctx.out / 'player-rig-source.json', contract)


def player_action_pose(original, rig, duration, period=None):
    """Retarget the selected source clips into native TP and camera rigs."""
    torso = original['bones'].get('torso', {'rotation': [0]*3, 'position': [0]*3})
    torso_rotation = sample_channel(torso.get('rotation'), 0, [0]*3)
    torso_position = sample_channel(torso.get('position'), 0, [0]*3)
    inverse_torso = [-v for v in torso_rotation]  # Selected clips: fixed X or identity.
    scale = sample_channel(original['bones'].get('body', {}).get('scale'), 0, [1]*3)
    body_position = sample_channel(original['bones'].get('body', {}).get('position'), 0, [0]*3)
    head_position = sample_channel(original['bones'].get('head', {}).get('position'), 0, [0]*3)
    head_pivot = [a+b-c for a,b,c in zip(rig['head']['pivot'], head_position, torso_position)]
    head_pivot = geometry_transform3(head_pivot, inverse_torso, rig['torso']['pivot'])
    bones = {'root': {'scale': scale, 'position': [body_position[0], body_position[1]+12*(1-scale[1]), body_position[2]]},
             'waist': {'rotation': [0, 0, 0]}, 'body': copy.deepcopy(torso),
             'head': {'rotation': {}, 'position': [a-b for a,b in zip(head_pivot, rig['head']['pivot'])]}}
    for side in ('right', 'left'):
        for limb in ('Arm', 'Leg'):
            bones[side+limb] = {'rotation': {}, 'position': {}, 'scale': {}}
    first_person = {side+'Arm': {'rotation': {}, 'position': {}, 'scale': {}} for side in ('right', 'left')}
    # The right basis is Mojang1.26.60.5 empty_hand. Mirror that camera basis
    # for the left arm, then apply each source arm's own stroke. This is an
    # adaptation, not Java ACTION calibration or proof of client visibility.
    fp_bases = {'right': ([95, -45, 115], [13.5, -10, 12]),
                'left': ([95, 45, -115], [-13.5, -10, 12])}
    initial = {side: player_limb_pose(original, rig, side, 'arm', 0) for side in ('right', 'left')}

    def into_fp(vector, side):
        initial_rotation = initial[side][0]
        for axis in (2, 1, 0):
            undo = [0]*3; undo[axis] = -initial_rotation[axis]
            vector = geometry_transform3(vector, undo)
        return geometry_transform3(vector, fp_bases[side][0])

    # Clap's source knots are not all tick-aligned. Preserve the knots as well
    # as tick samples, including the distinct final (non-looping) foot pose.
    for time in player_action_times(original, duration, period):
        seconds = time % period if period else time
        key = f'{time:g}'
        head = sample_channel(original['bones'].get('head', {}).get('rotation'), seconds, [0]*3)
        bones['head']['rotation'][key] = [head[0]-torso_rotation[0], head[1], head[2]]
        for side in ('right', 'left'):
            rotation, shoulder, stretch = player_limb_pose(original, rig, side, 'arm', seconds)
            source_shoulder = shoulder
            shoulder = geometry_transform3([a-b for a,b in zip(shoulder, torso_position)], inverse_torso, rig['torso']['pivot'])
            axes = [geometry_transform3(geometry_transform3([int(i == j) for i in range(3)], rotation), inverse_torso) for j in range(3)]
            local_rotation, _ = closest_cuboid_axes([[axes[j][i] for j in range(3)] for i in range(3)])
            pivot = [-5 if side == 'right' else 5, 22, 0]
            top = [-6 if side == 'right' else 6, 24, 0]
            scaled_top = [pivot[i]+(top[i]-pivot[i])*([1, stretch, 1][i]) for i in range(3)]
            transformed = geometry_transform3(scaled_top, local_rotation, pivot)
            bone = bones[f'{side}Arm']
            bone['rotation'][key] = local_rotation
            bone['position'][key] = [a-b for a,b in zip(shoulder, transformed)]
            bone['scale'][key] = [1, stretch, 1]
            fp_rotation, fp_position = fp_bases[side]
            axes = [into_fp(geometry_transform3([int(i == j) for i in range(3)], rotation), side) for j in range(3)]
            fp_angles, _ = closest_cuboid_axes([[axes[j][i] for j in range(3)] for i in range(3)])
            fp_arm = first_person[side+'Arm']
            fp_arm['rotation'][key] = fp_angles
            fp_arm['scale'][key] = [1, stretch, 1]
            delta = into_fp([a-b for a,b in zip(source_shoulder, initial[side][1])], side)
            base_top = geometry_transform3(top, fp_rotation, pivot)
            # Keep the camera shoulder anchored while fitting the source's
            # shortened shoulder-to-hand chord, just as in third person.
            moved_top = geometry_transform3(scaled_top, fp_angles, pivot)
            fp_arm['position'][key] = [a+b+c-d for a,b,c,d in zip(fp_position, delta, base_top, moved_top)]
            rotation, hip, stretch = player_limb_pose(original, rig, side, 'leg', seconds)
            top = [-1.9 if side == 'right' else 1.9, 12, 0]
            leg = bones[side+'Leg']
            leg['rotation'][key] = rotation
            leg['position'][key] = [a-b for a,b in zip(hip, top)]
            leg['scale'][key] = [1, stretch, 1]
    return rounded(bones), rounded(first_person)


def make_player_handwashing_animation(ctx):
    source = ctx.assets / "animations/player_wash.animation.json"
    original = unwrap_vectors(read_json(source)["animations"]["player_wash"])
    rig = {b['name']: b for b in read_json(ctx.assets / 'geo/drive_idle.geo.json')['minecraft:geometry'][0]['bones']}
    bones, first_person = player_action_pose(original, rig, 4, period=2)
    request = read_json(ROOT / 'player-presentation.json')['first_person_arm_requests']['handwash']
    destination = ctx.rp / "animations/handwashing_player.animation.json"
    write_json(destination, {"format_version": "1.8.0", "animations": {
        f"animation.{NS}.player.handwash": {"animation_length": 4, "loop": False,
            "blend_weight": "!query.is_first_person", "override_previous_animation": True, "bones": rounded(bones)},
        f"animation.{NS}.player.handwash_first_person": {"animation_length": 4, "loop": False,
            # Publish only this frame's request. A shared player owner resets
            # it in pre_animation and ORs it into the two left-part conditions.
            # Gate the pose too: a newly held map/offhand item may already show
            # its arm before the server's existing cancellation reaches client.
            # Assign before reading so standalone clients need no flag setup.
            "blend_weight": (f"{request} = query.is_first_person && !variable.is_using_vr && "
                             "!query.is_in_ui && !query.is_item_equipped('main_hand') && !query.is_item_equipped('off_hand') && "
                             f"query.anim_time >= 0 && query.anim_time < 4; return {request};"),
            "override_previous_animation": True, "bones": rounded(first_person)},
        f"animation.{NS}.player.handwash_stop": {"animation_length": 0.05,
            "blend_weight": f"{request} = 0; return 1;"}
    }})
    record(ctx, source, destination, "Original body hierarchy and shoulder/hand-tip retarget; rigid elbow approximation; independent first-person arm strokes with mirrored native left basis and bounded shared visibility request; no player definition override")
    record(ctx, ctx.assets / 'geo/drive_idle.geo.json', destination, "Original active player rig pivots and upper/lower-arm endpoints")


def make_player_chair_clap_animation(ctx):
    source = ctx.assets / "animations/player.animation.json"
    originals = unwrap_vectors(read_json(source)["animations"])
    original = originals['player_sit&clap']
    rig = {b['name']: b for b in read_json(ctx.assets / 'geo/drive_idle.geo.json')['minecraft:geometry'][0]['bones']}
    bones, first_person = player_action_pose(original, rig, 3)
    idle, _ = player_action_pose(originals['player_sit'], rig, 4.5)
    request = read_json(ROOT / 'player-presentation.json')['first_person_arm_requests']['chair_clap']
    destination = ctx.rp / "animations/chair_clap_player.animation.json"
    write_json(destination, {"format_version": "1.8.0", "animations": {
        f"animation.{NS}.player.chair_idle": {"animation_length": 4.5, "loop": True,
            "blend_weight": "!query.is_first_person", "override_previous_animation": True, "bones": idle},
        f"animation.{NS}.player.chair_idle_stop": {"animation_length": 0.05},
        f"animation.{NS}.player.chair_clap": {"animation_length": 3, "loop": False,
            "blend_weight": "!query.is_first_person", "override_previous_animation": True, "bones": bones},
        f"animation.{NS}.player.chair_clap_first_person": {"animation_length": 3, "loop": False,
            "blend_weight": (f"{request} = query.is_first_person && !variable.is_using_vr && "
                             "!query.is_in_ui && !query.is_item_equipped('main_hand') && !query.is_item_equipped('off_hand') && "
                             f"query.anim_time >= 0 && query.anim_time < 3; return {request};"),
            "override_previous_animation": True, "bones": first_person},
        f"animation.{NS}.player.chair_clap_stop": {"animation_length": 0.05,
            "blend_weight": f"{request} = 0; return 1;"}
    }})
    record(ctx, source, destination, "Original seated idle/clap body and limb endpoints; bounded clap TP/FP and chair-limited idle, no player definition override; rigid elbow/knee approximation")
    record(ctx, ctx.assets / 'geo/drive_idle.geo.json', destination, "Original active player rig pivots and segmented limb endpoints")


def preserve_imported_geometry(ctx):
    references = read_json(ROOT / "player-presentation.json")["rig_references"]
    for reference in references.values():
        relative = Path(reference).relative_to("runtime")
        source = ctx.assets / "geo" / relative.name
        name = relative.name.removesuffix(".geo.json")
        dest = ctx.out / relative
        write_json(dest, normalize_geo(source, f"geometry.{NS}.imported.{name}"))
        record(ctx, source, dest, "Full upstream bone/UV archive; unique identifier, valid version, nonnegative dimensions")
