#!/usr/bin/env node
// Static interaction gate. It enforces the boundary that makes the UI algebra
// meaningful: camera/URL effects only in the interpreter, no string-prefix
// routing in components, no raw interaction escape hatches.

import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const ROOT = process.cwd();
const SRC = path.join(ROOT, 'src');
const violations = [];

const contractsText = fs.readFileSync(
  path.join(SRC, 'interaction', 'contracts.ts'),
  'utf8',
);
const contractIds = new Set(
  [...contractsText.matchAll(/id: '([^']+)'/g)].map((match) => match[1]),
);

function walk(directory) {
  const entries = [];
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const full = path.join(directory, entry.name);
    if (entry.isDirectory()) entries.push(...walk(full));
    else if (/\.(ts|tsx)$/.test(entry.name) && !entry.name.endsWith('.test.ts')) {
      entries.push(full);
    }
  }
  return entries;
}

function relative(file) {
  return path.relative(ROOT, file).split(path.sep).join('/');
}

const CAMERA = new Set(['flyTo', 'fitBounds', 'easeTo', 'jumpTo', 'setCenter', 'setZoom']);
const URL_WRITES = new Set(['pushState', 'replaceState']);
const PREFIXES = new Set(['prov:', 'unit:', 'hist:', 'district:']);

for (const file of walk(SRC)) {
  const rel = relative(file);
  const text = fs.readFileSync(file, 'utf8');
  const source = ts.createSourceFile(
    file,
    text,
    ts.ScriptTarget.Latest,
    true,
    file.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
  );
  const inInteraction = rel.startsWith('src/interaction/');
  const inComponents = rel.startsWith('src/components/');
  const inMap = rel.startsWith('src/map/');
  const isEffects = rel === 'src/interaction/effects.ts';
  const isRuntime = rel === 'src/interaction/runtime.tsx';
  const isApp = rel === 'src/App.tsx';

  const report = (node, message) => {
    const position = source.getLineAndCharacterOfPosition(node.getStart(source));
    violations.push(`${rel}:${position.line + 1}:${position.character + 1} ${message}`);
  };

  if (inInteraction && /@ts-(ignore|expect-error)/.test(text)) {
    violations.push(`${rel}: @ts-ignore / @ts-expect-error is not allowed in the interaction core`);
  }

  const visit = (node) => {
    if (inInteraction && node.kind === ts.SyntaxKind.AnyKeyword) {
      report(node, 'explicit any is not allowed in the interaction core');
    }
    if (inInteraction && ts.isNonNullExpression(node)) {
      report(node, 'non-null assertion is not allowed in the interaction core');
    }
    if (ts.isImportDeclaration(node) && (inComponents || isApp)) {
      const specifier = node.moduleSpecifier;
      if (ts.isStringLiteral(specifier) && /(^|\/)store$/.test(specifier.text)) {
        report(node, 'components must dispatch actions, not import the legacy store');
      }
    }
    if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression)) {
      const name = node.expression.name.text;
      if (CAMERA.has(name) && !inMap && !isEffects) {
        report(node, `camera call ${name} is only allowed in map.ts or effects.ts`);
      }
      if ((name === 'addLayer' || name === 'addSource') && !inMap) {
        report(node, `${name} is only allowed in the map layer builder`);
      }
      if (URL_WRITES.has(name) && !isRuntime && !isEffects) {
        report(node, `URL write ${name} is only allowed in the interaction runtime`);
      }
      if (inComponents && name === 'startsWith') {
        const argument = node.arguments[0];
        if (argument && ts.isStringLiteralLike(argument) && PREFIXES.has(argument.text)) {
          report(node, `string-prefix routing ${argument.text} is not allowed in components`);
        }
      }
      if (inComponents && name === 'split') {
        const argument = node.arguments[0];
        if (argument && ts.isStringLiteralLike(argument) && argument.text === ':') {
          report(node, "splitting ids with ':' is not allowed in components; use HistoryNode.kind");
        }
      }
    }
    if (inComponents && ts.isStringLiteralLike(node) && node.text === 'Locate') {
      report(node, "use 'Show … on map', not 'Locate'");
    }
    if (ts.isJsxAttribute(node) && node.name.getText(source) === 'data-control') {
      const initializer = node.initializer;
      if (initializer && ts.isStringLiteral(initializer) && !contractIds.has(initializer.text)) {
        report(node, `data-control ${initializer.text} is not in CONTROL_CONTRACTS`);
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
}

if (violations.length > 0) {
  console.error('UI gate failed:');
  for (const violation of violations) console.error(`  ${violation}`);
  process.exit(1);
}

console.log('UI gate passed.');
