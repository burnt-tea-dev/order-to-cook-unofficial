// SPDX-License-Identifier: GPL-3.0-only
import { CommandPermissionLevel, CustomCommandParamType, CustomCommandStatus, system } from '@minecraft/server';

/** @typedef {import('@minecraft/server').CustomCommandRegistry} Registry */
/** @typedef {import('@minecraft/server').CustomCommand} Command */
/** @typedef {import('@minecraft/server').CustomCommandOrigin} Origin */
/** @typedef {import('@minecraft/server').Player} Player */

const MENU_MODE = 'ordertocook:menu_mode';
const NPC_MODE = 'ordertocook:npc_mode';
export const MAX_CUSTOM_NUTRITION = 10000;

/** @param {string} message */
function failure(message) { return { status: CustomCommandStatus.Failure, message }; }

/**
 * @param {Registry} registry
 * @param {{ isReady: () => boolean, devEnabled: () => boolean,
 *   rank: (origin: Origin) => string, newOrder: (player: Player) => string,
 *   newNpc: (player: Player, easterEgg: boolean) => string, removeNpc: (player: Player) => string,
 *   customMenu: (player: Player, mode: 'hand'|'inventory', nutrition: number) => string,
 *   openSettings: (player: Player) => void,
 *   notify: (player: Player, message: string) => void }} actions
 */
export function registerCommands(registry, actions) {
  /** @param {boolean} development */
  function unavailable(development) {
    if (!actions.isReady()) return failure('餐廳資料尚未載入。');
    if (development && !actions.devEnabled()) return failure('尚未啟用餐廳開發模式。');
  }

  /**
   * @param {Omit<Command, 'permissionLevel'>} command
   * @param {(args: any[]) => string | undefined} validate
   * @param {(player: Player, ...args: any[]) => string} run
   * @param {boolean} [development]
   */
  function registerPlayerCommand(command, validate, run, development = true) {
    registry.registerCommand({ ...command, permissionLevel: development ? CommandPermissionLevel.Host : CommandPermissionLevel.Admin },
      (origin, ...args) => {
        const unavailableResult = unavailable(development);
        if (unavailableResult) return unavailableResult;
        const player = /** @type {Player} */ (origin.sourceEntity);
        if (player?.typeId !== 'minecraft:player') return failure('這條指令只能由玩家執行。');
        const invalid = validate(args);
        if (invalid) return failure(invalid);
        system.run(() => {
          if (!player.isValid) return;
          try {
            const blocked = unavailable(development);
            actions.notify(player, blocked?.message ?? run(player, ...args));
          } catch (error) {
            console.warn(`[OrderToCook] ${command.name}: ${error}`);
            actions.notify(player, String(error));
          }
        });
        return { status: CustomCommandStatus.Success };
      });
  }

  registry.registerCommand({ name: 'ordertocook:rank', description: '顯示餐廳統計', permissionLevel: CommandPermissionLevel.Host },
    origin => unavailable(true) ?? { status: CustomCommandStatus.Success, message: actions.rank(origin) });
  registry.registerCommand({ name: 'ordertocook:config', description: '開啟本世界餐廳設定', permissionLevel: CommandPermissionLevel.Admin },
    origin => {
      const blocked = unavailable(false);
      if (blocked) return blocked;
      const player = /** @type {Player} */ (origin.sourceEntity);
      if (player?.typeId !== 'minecraft:player') return failure('這條指令只能由玩家執行。');
      system.run(() => actions.openSettings(player));
      return { status: CustomCommandStatus.Success };
    });
  registerPlayerCommand({ name: 'ordertocook:neworder', description: '刷新最近打單機' }, () => undefined, actions.newOrder);
  registerPlayerCommand({ name: 'ordertocook:removenpc', description: '移除附近顧客' }, () => undefined, actions.removeNpc);

  registry.registerEnum(NPC_MODE, ['caidan']);
  registerPlayerCommand({
    name: 'ordertocook:newnpc', description: '召喚一位到店顧客',
    optionalParameters: [{ name: NPC_MODE, type: CustomCommandParamType.Enum }]
  }, ([mode]) => mode === undefined || mode === 'caidan' ? undefined : '顧客種類只接受 caidan。',
  (player, mode) => actions.newNpc(player, mode === 'caidan'));

  registry.registerEnum(MENU_MODE, ['hand', 'inventory']);
  registerPlayerCommand({
    name: 'ordertocook:custommenu', description: '設定手上或物品欄物品的菜單營養',
    mandatoryParameters: [
      { name: MENU_MODE, type: CustomCommandParamType.Enum },
      { name: 'nutrition', type: CustomCommandParamType.Integer }
    ]
  }, ([mode, nutrition]) => {
    if (mode !== 'hand' && mode !== 'inventory') return '請指定 hand 或 inventory。';
    if (!Number.isInteger(nutrition) || nutrition < 1 || nutrition > MAX_CUSTOM_NUTRITION) {
      return `營養值須為 1 到 ${MAX_CUSTOM_NUTRITION} 的整數。`;
    }
  }, actions.customMenu, false);
}
