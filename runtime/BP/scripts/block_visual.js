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

  return { ensure, onLoad, forget, remove };
}
