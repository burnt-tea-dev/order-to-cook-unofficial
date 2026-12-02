// SPDX-License-Identifier: GPL-3.0-only
// Restaurant type: an owner's filter on which dishes of the bound menu customers
// may order. Bedrock extension; pinned Java OTC 1.3.7a has no such setting.
// Pure logic: classification reads only a menu entry's saved fields.

/** Supplying add-on, by item namespace. Unlisted namespaces are "other". */
export const SHOP_ADDONS = Object.freeze([
  ['vanilla', ['minecraft']],
  ['cookery', ['kaleidoscope_cookery']],
  ['chinesefood', ['kaleidoscope_chinesefood']],
  ['harvest', ['kaleidoscope_harvest']],
  ['ranching', ['kaleidoscope_ranching']],
  ['baking', ['kaleidoscope_baking']],
  ['fishing', ['kaleidoscope_fishing']],
  ['herbal', ['kaleidoscope_herbal']],
  ['grilling', ['kaleidoscope_grilling']],
  ['tavern', ['kaleidoscope_tavern']],
  ['world_liquor', ['kaleidoscope_world_liquor']],
  ['dim_wine', ['kaleidoscope_dim_wine']],
  ['nether', ['kaleidoscope_nether']],
  ['end', ['kaleidoscope_end']],
  ['sculk', ['kaleidoscope_sculk']],
  ['corecraft', ['cc']],
  ['other', []]
].map(/** @param {[string, string[]]} row */ ([id, namespaces]) => Object.freeze({ id, namespaces: Object.freeze(namespaces) })));
const ADDON_BY_NAMESPACE = new Map(SHOP_ADDONS.flatMap(addon => addon.namespaces.map(namespace => [namespace, addon.id])));

/** Food kinds. One dish may belong to several; "other" only when none fits. */
export const SHOP_KINDS = Object.freeze(['staple', 'soup', 'meat', 'seafood', 'veg', 'grill', 'bakery', 'dessert', 'dairy', 'drink', 'herbal', 'fresh', 'other']);

const words = text => new Set(text.split(' '));
const DRINK = words('tea juice wine beer brew mead liqueur cognac brandy sherry port porter latte coffee americano espresso cappuccino macchiato mocha cocoa lemonade smoothie milkshake drink soda cola sake whisky whiskey vodka rum champagne cocktail margarita fizz elixir douzhi biluochun oolong tieguanyin lapsang yuanyang pepsi sprite fanta lafite martell hennessy budweiser bottle syrup decoction whey');
const DRINK_PHRASES = ['pour_over', 'pearl_milk', 'dragon_egg_liquid'];
const SOUP = words('soup stew congee porridge broth chowder borscht paomo maocai oden ochazuke luosifen decoction');
const STAPLE = words('rice noodle noodles bun baozi mantou dumpling dumplings wonton bread toast pancake pancakes pasta pizza sandwich burger ramen udon don sushi nigiri maki temaki congee porridge risotto pilaf zongzi roujiamo shumai gow mein vermicelli bagel baguette samsa paella luosifen roll rolls loaf focaccia bowl paomo ochazuke fries chips');
const MEAT = words('pork beef chicken lamb mutton duck goose turkey steak ribs rib meat meats meatball meatballs ham sausage wing wings leg legs belly brisket quail rabbit yak donkey venison chop chops kabob liver offal tripe intestine gizzard trotter sirloin shank mince jerky alpaca buffalo bear capybara cassowary crocodile moose piglin strider hoglin endermite shulker yakitori pate foie tenderloin lung porkchop flesh tendril caterpillar');
const POULTRY = words('duck quail chicken goose turkey dragon');
const SEAFOOD = words('fish shrimp crab squid lobster clam clams oyster oysters eel sashimi roe seafood tuna salmon cod octopus calamari crayfish jellyfish nori kombu laver seaweed kelp karasumi bonito unagi otoro chutoro fishball conch tentacle tentacles stargazy pufferfish croaker flounder trout hairtail saury mackerel mullet grouper snakehead koi');
const VEG = words('salad vegetable vegetables tofu mushroom cabbage spinach eggplant potato potatoes tomato tomatoes corn cucumber bean sprouts choy lotus pumpkin carrot radish daikon taro greens fungus bamboo luffa melon chive scallion onion kimchi pickled sauerkraut chili broccoli cauliflower lettuce beetroot houttuynia peanut');
const GRILL = words('skewer skewers grilled roast roasted kabob smoked bbq barbecue yakitori seared grilling');
const BAKERY = words('bread cake tart cookie pie toast croissant donut muffin baguette pastry biscuit scone waffle pancake pancakes mooncake castella focaccia bagel madeleine chiffon palmier napoleon quiche taiyaki cheesecake loaf souffle go gao shell crisp corner');
const DESSERT = words('pudding candy candied jelly daifuku tangyuan chocolate yogurt custard mousse jam marmalade caramel mochi sugared cake tart cookie donut muffin paste souffle madeleine cheesecake mooncake taiyaki qingtuan popping chiffon napoleon palmier gao go');
const DESSERT_PHRASES = ['fruit_platter', 'ice_cream', 'shaved_ice', 'ice_cone', 'sweet_soup', 'double_skin_milk', 'rock_sugar', 'sesame_ball', 'cinnamon_roll', 'cinnamon_apple', 'pineapple_bun', 'egg_tart'];
const DAIRY = words('egg eggs omelette cheese milk yogurt butter cream ricotta mozzarella chhurpi whey ghee fondue gratin custard');
const HERBAL = words('decoction pill ginseng goji jujube reishi cordyceps angelica licorice mugwort honeysuckle chrysanthemum herb herbal healing dregs');
const RAW = words('raw live fresh cleaned');
// An item named only by produce words is an ingredient, not a prepared dish.
const PRODUCE = words('apple banana mango lychee longan loquat papaya peach pear persimmon mandarin orange lemon grape grapes berry berries blueberry strawberry raspberry pineapple coconut fruit star passion sweet cucumber daikon bok choy napa cabbage spinach eggplant corn tomato lettuce broccoli cauliflower onion bell pepper chili green red gold golden enchanted glow ice blue crimson warped poisonous dream peanut peeled cracked lotus seeds potato carrot beetroot melon slice chorus taro luffa water bamboo houttuynia sichuan dried kelp honey platter gilded end');

/** The dish ID without Grilling's animation/quality or wine-vintage suffixes. */
export function foodBasePath(typeId) {
  const path = String(typeId || '').toLowerCase().split(':').pop() || '';
  return path.replace(/(_cuisine)?_q\d+$|_native_plain$|_java_three_alt$|_emp\d*$/, '');
}

export function foodAddon(food) {
  const typeId = String(food?.typeId || '').toLowerCase();
  const namespace = typeId.includes(':') ? typeId.split(':')[0] : 'minecraft';
  return ADDON_BY_NAMESPACE.get(namespace) || 'other';
}

/** @returns {string[]} kinds in SHOP_KINDS order; never empty */
export function foodKinds(food) {
  const addon = foodAddon(food);
  const path = foodBasePath(food?.typeId);
  const tokens = path.split(/[_.\-/]/).filter(Boolean);
  const has = set => tokens.some(token => set.has(token));
  const phrase = list => list.some(text => ('_' + path + '_').includes('_' + text + '_'));
  const kinds = new Set();
  const teaLike = tokens.includes('tea') || tokens.includes('wine');
  // Tea eggs and cocoa cookies are named after a flavouring, not served in a cup.
  const flavored = tokens.includes('egg') || tokens.includes('eggs') || has(BAKERY);
  if (food?.servingKind === 'drink' || (has(DRINK) && !flavored) || phrase(DRINK_PHRASES) ||
      (addon === 'dim_wine' && !tokens.includes('grape')) ||
      (tokens.at(-1) === 'milk' && !phrase(DESSERT_PHRASES) && !tokens.includes('condensed'))) kinds.add('drink');
  const drink = kinds.has('drink');
  if (!drink || tokens.includes('decoction')) {
    if (has(SOUP) || phrase(['hot_pot', 'buddha_jumps_over_the_wall']) || (tokens.at(-1) === 'pot' && !tokens.includes('dry'))) kinds.add('soup');
  }
  if (!drink) {
    if (has(STAPLE)) kinds.add('staple');
    // "fish-flavoured" pork and poultry eggs name a seasoning or an egg dish.
    const fishFlavored = phrase(['fish_flavored']);
    const eggDish = tokens.some((token, index) => (token === 'egg' || token === 'eggs') && POULTRY.has(tokens[index - 1]));
    const meatTokens = tokens.filter((token, index) => MEAT.has(token) &&
      !(POULTRY.has(token) && (tokens[index + 1] === 'egg' || tokens[index + 1] === 'eggs')));
    if (meatTokens.length || phrase(['lion_head', 'rabbit_head', 'four_joy'])) kinds.add('meat');
    if (addon === 'fishing' || tokens.some(token => SEAFOOD.has(token) && !(token === 'fish' && fishFlavored))) kinds.add('seafood');
    if (has(GRILL) || addon === 'grilling' && tokens.includes('skewer')) kinds.add('grill');
    if (has(BAKERY) || phrase(['cinnamon_roll', 'pineapple_bun', 'egg_tart', 'sesame_ball', 'french_toast'])) kinds.add('bakery');
    const savoryPie = tokens.includes('pie') && (kinds.has('meat') || kinds.has('seafood'));
    if (((has(DESSERT) || phrase(DESSERT_PHRASES)) && !kinds.has('meat') && !kinds.has('seafood')) ||
        (tokens.includes('pie') && !savoryPie)) kinds.add('dessert');
    if ((has(DAIRY) || eggDish) && !phrase(['magma_cream', 'ice_cream'])) kinds.add('dairy');
    if (has(VEG) && !kinds.has('meat') && !kinds.has('seafood')) kinds.add('veg');
  }
  if (addon === 'herbal' || has(HERBAL)) kinds.add('herbal');
  if (!teaLike && (RAW.has(tokens[0]) || (tokens.length && tokens.every(token => PRODUCE.has(token))))) kinds.add('fresh');
  if (!kinds.size) kinds.add('other');
  return SHOP_KINDS.filter(kind => kinds.has(kind));
}

/** Saved shape: { kinds: string[], addons: string[] }. Empty lists do not restrict.
 * @returns {{kinds: string[], addons: string[]} | undefined | null} undefined = no restriction, null = invalid */
export function normalizeShopType(value) {
  if (value === undefined) return undefined;
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const pick = (list, allowed) => {
    if (list === undefined) return [];
    if (!Array.isArray(list) || list.some(id => typeof id !== 'string' || !allowed.includes(id))) return null;
    return allowed.filter(id => list.includes(id));
  };
  if (Object.keys(value).some(key => key !== 'kinds' && key !== 'addons')) return null;
  const kinds = pick(value.kinds, SHOP_KINDS);
  const addons = pick(value.addons, SHOP_ADDONS.map(addon => addon.id));
  if (kinds === null || addons === null) return null;
  return kinds.length || addons.length ? { kinds, addons } : undefined;
}

/** A dish fits when it is of any chosen kind AND from any chosen add-on. */
export function matchesShopType(food, shopType) {
  const type = normalizeShopType(shopType);
  if (!type) return true;
  return (!type.kinds.length || foodKinds(food).some(kind => type.kinds.includes(kind))) &&
    (!type.addons.length || type.addons.includes(foodAddon(food)));
}

/** The dishes customers may order. A type that fits no dish of the menu does
 * not close the restaurant: the whole menu is offered and `fallback` is set. */
export function shopOrderPool(menu, shopType) {
  const list = Array.isArray(menu) ? menu : [];
  const type = normalizeShopType(shopType);
  if (!type) return { pool: list, restricted: false, fallback: false, matched: list.length };
  const pool = list.filter(food => matchesShopType(food, type));
  return pool.length ? { pool, restricted: true, fallback: false, matched: pool.length }
    : { pool: list, restricted: true, fallback: true, matched: 0 };
}

/** How many dishes of a menu each kind and add-on has (for the choice form). */
export function shopTypeCounts(menu) {
  const kinds = Object.fromEntries(SHOP_KINDS.map(kind => [kind, 0]));
  const addons = Object.fromEntries(SHOP_ADDONS.map(addon => [addon.id, 0]));
  for (const food of Array.isArray(menu) ? menu : []) {
    for (const kind of foodKinds(food)) kinds[kind]++;
    addons[foodAddon(food)]++;
  }
  return { kinds, addons };
}
