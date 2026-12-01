# SPDX-License-Identifier: GPL-3.0-only
"""User-local player riding assets for the shared composer."""

import copy

from .animations import unwrap_vectors
from .common import NS, ROOT, read_json, write_json
from .player_poses import segmented_player_action_pose, segmented_player_geometry


def make_player_riding_source(ctx, natives):
    """Export a user-local input for the single shared player composer.

    Native geometry stays in this local bundle, with its supplied license.
    This exports TP model animation only, never a camera or rideable offset.
    """
    descriptor = read_json(ROOT / 'player-presentation.json')['riding']
    animations, aliases, variants, visibility = {}, {}, {}, {}
    for variant, filename in (('classic', 'drive_idle'), ('slim', 'drive_idle_alex')):
        native = natives[variant]
        native_rig = {b['name']: b for b in native['minecraft:geometry'][0]['bones']}
        rig = {b['name']: b for b in read_json(ctx.assets / f'geo/{filename}.geo.json')['minecraft:geometry'][0]['bones']}
        identifier = f'geometry.{NS}.player.riding_{variant}'
        model = segmented_player_geometry(native, rig, identifier)
        # All player geometry aliases share the actor's locator table. Native
        # Geometry.default already owns lead_hold; declaring it again with
        # Slim's different Y offset makes Bedrock discard that definition.
        # Keep the original Item bone and its elbow parent, and leave the
        # shared locator to the unchanged native player geometry.
        for bone in model['minecraft:geometry'][0]['bones']:
            locators = bone.get('locators', {})
            locators.pop('lead_hold', None)
            if not locators:
                bone.pop('locators', None)
        path = f'RP/models/entity/ordertocook_riding_{variant}.geo.json'
        write_json(ctx.out / path, model)
        variants[variant] = {'geometry': identifier, 'file': path,
            'arm_pivots': {side: native_rig[side+'Arm']['pivot'] for side in ('right', 'left')}}
        for bone in model['minecraft:geometry'][0]['bones']:
            name = bone['name']
            if name not in native_rig and ('forearm' in name or 'shin' in name):
                side = 'right' if '_right_' in name else 'left'
                parent = ('Sleeve' if name.endswith('_sleeve') else 'Pants' if name.endswith('_pants')
                          else 'Arm' if '_forearm' in name else 'Leg')
                visibility[name] = side+parent
        originals = read_json(ctx.assets / 'animations/drive.animation.json')['animations']
        for mode, name in enumerate(descriptor['clips']):
            original = unwrap_vectors(originals[name])
            duration = original['animation_length']
            bones = segmented_player_action_pose(original, rig, model, duration)
            # Forge calls renderGeoRiderBody inside vanilla's parent matrix.
            # GeoObjectRenderer adds (0.5,0.51,0.5); RiderGeoRenderer cancels
            # all of it, then applies -(standing bbHeight - 4/16). Vanilla
            # already used -1.501 before the cancelling model flips.
            # This is the resulting MODEL frame, not an eye or seat correction.
            bones['root']['position'][1] += 16 * (1.501 - 1.8 + 4/16)
            bones['root']['rotation'] = [0, 0, 0]
            bones['waist'].update(position=[0, 0, 0], scale=[1, 1, 1])
            bones['body'].setdefault('scale', [1, 1, 1])
            head = bones.pop('head')
            groups = {'body': bones, 'head': {'head': head}}
            for side in ('right', 'left'):
                names = [side+'Arm', f'ordertocook_{side}_arm_view', f'ordertocook_{side}_arm_body',
                         f'ordertocook_{side}_forearm', f'ordertocook_{side}_forearm_sleeve']
                groups[side] = {key: bones.pop(key) for key in names}
            for part, selected in groups.items():
                alias = f'otc_drive_{variant}_{mode}_{part}'
                key = f'animation.{NS}.player.riding.{variant}.{name}.{part}'
                aliases[alias] = key
                animations[key] = {'animation_length': duration, 'loop': True if mode < 2 else 'hold_on_last_frame',
                    'anim_time_update': 'q.state_time', 'bones': selected}
                # Head rotation adds to native look, so the player can still
                # look around. Body/limbs replace the native riding channels.
                if part != 'head':
                    animations[key]['override_previous_animation'] = True
    write_json(ctx.out / 'RP/animations/ordertocook_player_riding.animation.json',
               {'format_version': '1.8.0', 'animations': animations})
    states = {'default': {}}
    targets = []
    prop = "q.property('" + descriptor['action_property'] + "')"
    for phase in range(2):
        for mode in range(len(descriptor['clips'])):
            name = f'drive_{mode}_{phase}'
            code = mode + phase*8
            targets.append({name: f'variable.ordertocook_drive_tp ? ({prop} == {code}) : 0'})
            playing = []
            for index, variant in enumerate(('classic', 'slim'), 1):
                gate = f'variable.ordertocook_drive_tp && variable.ordertocook_drive_variant == {index}'
                for part in ('body', 'head', 'right', 'left'):
                    weight = gate
                    if part in ('right', 'left'):
                        slot = 'main_hand' if part == 'right' else 'off_hand'
                        # IE, TACZ and native held-item actions retain each
                        # occupied arm; an empty opposite arm can still drive.
                        weight += f" && !q.is_item_equipped('{slot}')"
                    playing.append({f'otc_drive_{variant}_{mode}_{part}': weight})
            states[name] = {'animations': playing,
                            'transitions': [{'default': '!variable.ordertocook_drive_tp'}]}
    # A real mount/skin/view transition must never expose a standing bind pose
    # while the controller selects its first state.
    states['default']['animations'] = copy.deepcopy(states['drive_0_0']['animations'])
    states['default']['transitions'] = targets
    for name, state in states.items():
        if name != 'default':
            state['transitions'] += [row for row in targets if name not in row]
    controller = f'controller.animation.{NS}.player.riding'
    write_json(ctx.out / 'RP/animation_controllers/ordertocook_player_riding.json',
               {'format_version': '1.10.0', 'animation_controllers': {
                   controller: {'initial_state': 'default', 'states': states}}})
    aliases['otc_player_riding'] = controller
    write_json(ctx.out / 'player-riding.json', {'schema': 1, 'entity_type': descriptor['entity_type'],
        'action_property': descriptor['action_property'], 'action_max': 12,
        'variants': variants, 'animations': aliases, 'part_visibility': visibility,
        'files': [row['file'] for row in variants.values()] + [
            'RP/animations/ordertocook_player_riding.animation.json',
            'RP/animation_controllers/ordertocook_player_riding.json']})
