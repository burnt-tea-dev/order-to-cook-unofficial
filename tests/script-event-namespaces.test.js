// SPDX-License-Identifier: GPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import ts from 'typescript';

test('every OTC script event subscription passes the ordertocook namespace to Bedrock', () => {
  const runtime = new URL('../runtime/BP/scripts/', import.meta.url);
  const tests = new URL('./', import.meta.url);
  const docs = new URL('../docs/FOOD-PROVIDERS.md', import.meta.url);
  const scripts = [
    ...readdirSync(runtime, { recursive: true }).filter(name => name.endsWith('.js'))
      .map(name => new URL(name, runtime)),
    ...readdirSync(tests).filter(name => name.startsWith('bedrock-') && name.endsWith('.js'))
      .map(name => new URL(name, tests))
  ];
  const sources = scripts.map(url => [url.pathname, readFileSync(url, 'utf8')]);
  for (const [, source] of readFileSync(docs, 'utf8').matchAll(/```js\r?\n([\s\S]*?)```/g)) {
    sources.push([docs.pathname, source]);
  }

  let subscriptions = 0;
  for (const [filename, source] of sources) {
    if (!source.includes('scriptEventReceive')) continue;
    const file = ts.createSourceFile(filename, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
    function visit(node) {
      if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression) &&
          node.expression.name.text === 'subscribe' && ts.isPropertyAccessExpression(node.expression.expression) &&
          node.expression.expression.name.text === 'scriptEventReceive') {
        subscriptions++;
        const { line } = file.getLineAndCharacterOfPosition(node.getStart(file));
        const at = `${filename}:${line + 1}`;
        const options = node.arguments[1];
        assert.ok(options && ts.isObjectLiteralExpression(options), `${at} must pass filter options`);
        const namespaces = options.properties.find(property =>
          ts.isPropertyAssignment(property) && property.name.getText(file) === 'namespaces');
        assert.ok(namespaces && ts.isArrayLiteralExpression(namespaces.initializer), `${at} must list namespaces`);
        assert.deepEqual(namespaces.initializer.elements.map(element => ts.isStringLiteral(element) && element.text),
          ['ordertocook'], at);
      }
      ts.forEachChild(node, visit);
    }
    visit(file);
  }
  assert.ok(subscriptions > 0);
});
