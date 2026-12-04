// SPDX-License-Identifier: GPL-3.0-only

const ANCHOR = "ordertocook:visual_anchor";
const samePosition = (a, b) => a.x === b.x && a.y === b.y && a.z === b.z;
const anchorKey = (dimension, location) => `${dimension.id}:${location.x},${location.y},${location.z}`;

/**
 * Keep one persistent display actor per anchor block. The caller decides
 * which block owns the display and which synced properties describe its pose.
 */
export function createBlockVisual(typeId, matchesBlock, rotationFor) {
  const attached = new Map();
  const anchors = new Map();
  const actorLocation = location => ({ x: location.x + 0.5, y: location.y, z: location.z + 0.5 });

  function forget(entityId) {
    const key = anchors.get(entityId);
    if (key && attached.get(key)?.id === entityId) attached.delete(key);
    anchors.delete(entityId);
  }

  function connect(block, entity) {
    const key = anchorKey(block.dimension, block.location);
    const current = attached.get(key);
    if (current?.isValid && current.id !== entity.id) {
      entity.remove();
      return current;
    }
    if (current && current.id !== entity.id) forget(current.id);
    attached.set(key, entity);
    anchors.set(entity.id, key);
    return entity;
  }

  function follow(block, entity) {
    const location = actorLocation(block.location);
    if (!samePosition(location, entity.location)) entity.teleport(location);
    const rotation = rotationFor(block);
    const previous = entity.getRotation();
    if (previous.x !== 0 || (previous.y - rotation) % 360 !== 0) entity.setRotation({ x: 0, y: rotation });
  }

  function find(dimension, location) {
    const current = attached.get(anchorKey(dimension, location));
    if (current?.isValid) return [current];
    if (current) forget(current.id);
    // A persisted actor can be visible before its entity-load callback runs.
    return dimension.getEntities({ type: typeId, location: actorLocation(location), maxDistance: 1 })
      .filter(entity => {
        const anchor = entity.getDynamicProperty(ANCHOR);
        return typeof anchor === "object" && samePosition(anchor, location);
      });
  }

  function ensure(block) {
    const existing = find(block.dimension, block.location);
    let entity = existing[0];
    if (!entity) {
      entity = block.dimension.spawnEntity(typeId, actorLocation(block.location), {
        initialRotation: rotationFor(block),
      });
      try {
        entity.setDynamicProperty(ANCHOR, block.location);
      } catch (error) {
        entity.remove();
        throw error;
      }
    }
    for (const duplicate of existing.slice(1)) duplicate.remove();
    entity = connect(block, entity);
    follow(block, entity);
    return entity;
  }

  function onLoad(entity) {
    if (entity.typeId !== typeId || !entity.isValid) return undefined;
    const location = entity.getDynamicProperty(ANCHOR);
    if (typeof location !== "object") {
      entity.remove();
      return undefined;
    }
    const block = entity.dimension.getBlock(location);
    if (!block || block.typeId === "minecraft:unknown") return undefined;
    if (!matchesBlock(block)) {
      entity.remove();
      forget(entity.id);
      return undefined;
    }
    follow(block, connect(block, entity));
    return block;
  }

  function remove(dimension, location) {
    for (const entity of find(dimension, location)) {
      entity.remove();
      forget(entity.id);
    }
  }

  function has(block) {
    return attached.get(anchorKey(block.dimension, block.location))?.isValid === true;
  }

  return { ensure, onLoad, forget, remove, has };
}


const FACING_YAW = { north: 180, south: 0, west: 90, east: -90 };

/** Publish changes immediately; the client animates between these updates. */
export function createEquipmentVisual(blockId) {
  const typeId = `${blockId}_visual`;
  const visual = createBlockVisual(typeId, block => block.typeId === blockId,
    block => FACING_YAW[String(block.permutation.getState("minecraft:cardinal_direction"))] ?? FACING_YAW.north);
  const requested = new WeakMap();

  function sync(block, properties, motion) {
    const entity = visual.ensure(block);
    let previous = requested.get(entity);
    if (!previous) {
      previous = { properties: new Map(), revision: Number(entity.getProperty("ordertocook:pose_revision")) || 0 };
      requested.set(entity, previous);
    }
    for (const [key, value] of Object.entries(properties)) {
      if (previous.properties.get(key) === value) continue;
      entity.setProperty(`ordertocook:${key}`, value);
      previous.properties.set(key, value);
    }
    if (motion && previous.motion !== motion.key) {
      const revision = (previous.revision + 1) % 65536;
      entity.setProperty("ordertocook:pose_age", motion.age);
      entity.setProperty("ordertocook:pose_revision", revision);
      Object.assign(previous, { motion: motion.key, revision });
    }
    return entity;
  }

  function onLoad(entity) {
    const block = visual.onLoad(entity);
    requested.delete(entity);
    return block;
  }

  return { ...visual, typeId, sync, onLoad };
}
