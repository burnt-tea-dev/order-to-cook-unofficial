// SPDX-License-Identifier: GPL-3.0-only
import { DEFAULT_CONFIG } from './config.js';

const MAX_INT = 2147483647;
// Bedrock pays custom item currency one inventory stack at a time.
const MAX_REWARD_COUNT = 100;
const MAX_REWARD_MULTIPLIER = 10;
const integer = (value, min = 0, max = MAX_INT) => Number.isInteger(value) && value >= min && value <= max;
const number = (value, min = 0, max = MAX_INT) => Number.isFinite(value) && value >= min && value <= max;

/**
 * @typedef {{ key: string, label: string, initial: unknown, valid: (value: any) => boolean,
 *   hint?: string, legacy?: boolean, runtimeKey?: string, index?: number }} SettingField
 */

/** @returns {SettingField} */
function field(key, label, valid, hint, options = {}) {
  return { key, label, initial: DEFAULT_CONFIG[key], valid, hint, ...options };
}
const rewardCount = (key, label) => field(key, label, value => integer(value, 0, MAX_REWARD_COUNT), '0 至 100 的整數');
const rate = (key, label, options = {}) => field(key, label, value => number(value, 0, 1), '0 至 1（如 0.3 = 30%）', options);
const multiplier = (key, label) => field(key, label, value => number(value, 0, MAX_REWARD_MULTIPLIER), '0 至 10（如 1.8）');
const toggle = (key, label, initial = DEFAULT_CONFIG[key]) =>
  field(key, label, value => typeof value === 'boolean', undefined, { initial, legacy: true });
const intList = (length, max) => value => Array.isArray(value) && value.length === length &&
  value.every(entry => integer(entry, 0, max));

/** Fields from the pinned Java ModConfig, grouped for the native form. */
export const CONFIG_SECTIONS = [
  { title: '打單機與到店顧客', fields: [
    field('maxOrderMachinesWithin24', '附近打單機放置上限', value => integer(value, -2147483648), '整數，最少 1 台', { legacy: true }),
    field('orderMachineRefreshSeconds', '訂單刷新間隔（秒）', value => integer(value, 10, 86400), '10 至 86400 秒', { legacy: true }),
    field('walkInAttemptIntervalSeconds', '到店顧客嘗試間隔（秒）', value => integer(value, 1), '1 秒以上整數', { runtimeKey: 'walkInIntervalMs' }),
    field('orderMachineUpgradeBoardHunger', '升級營養門檻（0 到 8 級）', intList(9, 10000), '9 個 0 至 10000 的整數，以逗號分隔', { legacy: true }),
    ...DEFAULT_CONFIG.walkInChances.slice(1).map((initial, index) => rate(
      `walkInChanceLevel${index + 1}`, `${index + 1} 級到店機率`,
      { initial, runtimeKey: 'walkInChances', index: index + 1 }
    )),
  ] },
  { title: '訂單種類與稀有度', fields: [
    ...['White', 'Green', 'Blue', 'Purple', 'Red'].map((color, index) => field(
      `weight${color}`, `${['白', '綠', '藍', '紫', '紅'][index]}色訂單權重`, integer, '0 以上整數',
      { initial: DEFAULT_CONFIG.tierWeights[index], runtimeKey: 'tierWeights', index }
    )),
    rate('deliveryRate', '外送單機率', { legacy: true }),
    rate('urgentRate', '急單基礎機率'),
    rate('longDistanceDeliveryChance', '外送轉為長途的機率'),
  ] },
  { title: '貨幣與訂單報酬', fields: [
    field('customCurrencyItem', '貨幣物品 ID（留空使用 oTc 幣）', value => typeof value === 'string', '如 minecraft:emerald', { legacy: true }),
    field('defaultCoinArray', '各稀有度基本獎勵（白、綠、藍、紫、紅）', intList(5, MAX_REWARD_COUNT), '5 個 0 至 100 的整數，以逗號分隔'),
    rewardCount('rushBonus', '急單額外獎勵'),
    multiplier('deliveryMultiplier', '外送獎勵倍率'),
    multiplier('longDistanceDeliveryMultiplier', '長途外送獎勵倍率'),
  ] },
  { title: '顧客外觀與小費', fields: [
    rate('customerFemaleRate', '普通顧客使用窄版皮膚的機率'),
    toggle('customMultipleCustomerSkins', '使用資源包的自訂顧客皮膚'),
    rate('easterEggCustomerRate', '彩蛋顧客機率'),
    field('namesLanguage', '顧客姓名語言', value => value === 'zh_cn' || value === 'en_us', 'zh_cn 或 en_us', { initial: 'zh_cn' }),
    rate('tipNormalChance', '一般訂單小費機率'),
    rate('tipUrgentChance', '急單小費機率'),
    rate('tipEasterEggCustomerChance', '彩蛋顧客小費機率'),
    rewardCount('tipMin', '平日小費下限'),
    rewardCount('tipMax', '平日小費上限'),
    rewardCount('rainTipMin', '雨天小費下限'),
    rewardCount('rainTipMax', '雨天小費上限'),
  ] },
  { title: '包裝與開發模式', fields: [
    toggle('countertopConsumeLeather', '包裝外帶袋時消耗皮革'),
    toggle('devMode', '開發模式（主機管理員可改）', false),
  ] },
];

const extendedFields = CONFIG_SECTIONS.flatMap(section => section.fields).filter(field => !field.legacy);

export function extendWorldSettings(settings, patch) {
  let changed = false;
  for (const field of extendedFields) {
    if (!Object.hasOwn(patch, field.key)) continue;
    const value = patch[field.key];
    if (!field.valid(value)) throw new Error(`${field.key} 格式錯誤（${field.hint}）。`);
    settings[field.key] = value;
    changed = true;
  }
  return changed;
}

export function restaurantSettingOverrides(settings) {
  const overrides = {};
  for (const field of extendedFields) {
    const value = settings[field.key];
    if (!field.valid(value)) continue;
    const key = field.runtimeKey ?? field.key;
    if (field.index !== undefined) {
      overrides[key] ??= [...DEFAULT_CONFIG[key]];
      overrides[key][field.index] = value;
    } else {
      overrides[key] = key === 'walkInIntervalMs' ? value * 1000 : value;
    }
  }
  return overrides;
}

export function settingValue(settings, field) {
  let value = settings[field.key];
  if (field.key === 'customCurrencyItem') value = settings.currencyItem;
  if (field.key === 'orderMachineRefreshSeconds') value = settings.refreshMs / 1000;
  // Old refresh intervals can be displayed without silently replacing them.
  if (field.key === 'orderMachineRefreshSeconds' && Number.isFinite(value)) return value;
  return field.valid(value) ? value : field.initial;
}

export function parseSetting(field, input) {
  if (typeof field.initial === 'boolean') return input;
  if (typeof input !== 'string') return undefined;
  if (Array.isArray(field.initial)) return input.split(/[,，]/).map(part => parseNumber(part));
  return typeof field.initial === 'number' ? parseNumber(input) : input.trim();
}

function parseNumber(text) {
  return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(text.trim()) ? Number(text) : NaN;
}
