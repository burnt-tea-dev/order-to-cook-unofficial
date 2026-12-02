// SPDX-License-Identifier: GPL-3.0-only
import { readFileSync } from 'node:fs';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '../.tools/blockbench/node_modules/playwright-core/index.mjs';

const editor = fileURLToPath(new URL('../.tools/blockbench/blockbench-5.2.2', import.meta.url));
const origin = 'http://blockbench.local';
const contentTypes = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css' };
const models = JSON.parse(readFileSync(0, 'utf8'));
const browser = await chromium.launch({
    executablePath: process.env.BLOCKBENCH_CHROME || '/usr/bin/google-chrome',
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});

try {
    const context = await browser.newContext({ serviceWorkers: 'block' });
    await context.route('**/*', async route => {
        const url = new URL(route.request().url());
        const file = resolve(editor, '.' + (url.pathname === '/' ? '/index.html' : url.pathname));
        if (url.origin !== origin || !file.startsWith(editor + sep)) return route.abort();
        try {
            await route.fulfill({ path: file, contentType: contentTypes[extname(file)] });
        } catch (error) {
            if (error.code !== 'ENOENT') throw error;
            await route.fulfill({ status: 404 });
        }
    });
    await context.routeWebSocket('**/*', socket => socket.close());
    const page = await context.newPage();
    page.on('pageerror', error => console.error(error));
    await page.goto(origin);
    await page.waitForFunction(() => globalThis.Blockbench?.setup_successful);
    await context.setOffline(true);

    const exports = await page.evaluate(async models => {
        if (Blockbench.version !== '5.2.2') throw new Error(`Unexpected Blockbench ${Blockbench.version}`);
        const exports = {};
        for (const { name, model } of models) {
            try {
                // Java ignores editor groups and inflate. Block materials use a 16-unit UV grid.
                const elements = model.elements.map(({ from, to, rotation, faces }) => ({
                    from: from.map((value, axis) => Math.min(value, to[axis])),
                    to: to.map((value, axis) => Math.max(value, from[axis])),
                    rotation,
                    faces,
                }));
                Formats.java_block.new();
                Codecs.java_block.parse({ elements, textures: model.textures, texture_size: [16, 16] },
                    `assets/ordertocook/models/${name}.json`, { resolve_parent: false });
                for (const [index, cube] of Cube.all.entries()) {
                    // The preview applies Java rescale through the mesh. Bedrock exports plain dimensions.
                    if (cube.rescale) {
                        const scale = cube.mesh.scale.toArray();
                        for (const [axis, pivot] of cube.origin.entries()) {
                            cube.from[axis] = pivot + (cube.from[axis] - pivot) * scale[axis];
                            cube.to[axis] = pivot + (cube.to[axis] - pivot) * scale[axis];
                        }
                        cube.rescale = false;
                    }
                    for (const [side, face] of Object.entries(elements[index].faces)) {
                        cube.faces[side].material_name = face.texture.startsWith('#')
                            ? model.textures[face.texture.slice(1)] : face.texture;
                    }
                }
                Formats.bedrock_block.convertTo();
                if (Group.all.length) {
                    Group.all[0].name = 'root';
                    Group.all[0].origin = [0, 0, 0];
                }
                Project.geometry_name = `ordertocook.${name.replaceAll('/', '.')}`;
                exports[name] = Codecs.bedrock.compile({ raw: true, visible_box: false });
                await Project.close(true);
            } catch (error) {
                throw new Error(`${name}: ${error.message}`);
            }
        }
        return exports;
    }, models);
    process.stdout.write(JSON.stringify(exports));
} finally {
    await browser.close();
}
