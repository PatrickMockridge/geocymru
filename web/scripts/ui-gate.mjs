#!/usr/bin/env node
// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

// Static interaction gate. It enforces the boundary that makes the UI algebra
// meaningful: camera/URL effects only in the interpreter, no string-prefix
// routing in components, no raw interaction escape hatches.

import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const ROOT = process.cwd();
const SRC = path.join(ROOT, 'src');
const REPO_ROOT = path.resolve(ROOT, '..');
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
const LAYER_MUTATORS = new Set([
  'addLayer',
  'addSource',
  'removeLayer',
  'removeSource',
  'setFilter',
  'setLayoutProperty',
  'setPaintProperty',
]);
const AMBIENT_READS =
  /\b(fetch|localStorage|window|document)\b|Math\.random|Date\.now|new\s+Date|performance\.now/;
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
  const isMapEntry = rel === 'src/map/map.ts';
  const isPureMap = rel === 'src/map/scene.ts' || rel === 'src/map/layerPlan.ts';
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
  if (
    ((inInteraction && !isEffects && !isRuntime) || isPureMap) &&
    AMBIENT_READS.test(text)
  ) {
    violations.push(
      `${rel}: ambient reads (fetch/window/document/Date/random) are not allowed in a pure core`,
    );
  }
  if ((inMap || inInteraction) && /generated_at/.test(text)) {
    violations.push(`${rel}: generated_at is publication metadata, not a render input`);
  }
  if (/dangerouslySetInnerHTML|\.innerHTML\s*=/.test(text)) {
    violations.push(`${rel}: raw HTML injection is not allowed; render typed spans`);
  }

  const visit = (node) => {
    if (inInteraction && node.kind === ts.SyntaxKind.AnyKeyword) {
      report(node, 'explicit any is not allowed in the interaction core');
    }
    if (inInteraction && ts.isNonNullExpression(node)) {
      report(node, 'non-null assertion is not allowed in the interaction core');
    }
    if (ts.isImportDeclaration(node)) {
      const specifier = node.moduleSpecifier;
      if (ts.isStringLiteral(specifier) && /(^|\/)store$/.test(specifier.text) && (inComponents || isApp)) {
        report(node, 'components must dispatch actions, not import the legacy store');
      }
      if (
        ts.isStringLiteral(specifier) &&
        specifier.text === 'maplibre-gl' &&
        !node.importClause?.isTypeOnly &&
        !isMapEntry &&
        rel !== 'src/map/terrain.ts'
      ) {
        report(node, 'value imports of maplibre-gl are only allowed in map.ts or terrain.ts');
      }
    }
    if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression)) {
      const name = node.expression.name.text;
      if (CAMERA.has(name) && !isMapEntry && !isEffects) {
        report(node, `camera call ${name} is only allowed in map.ts or effects.ts`);
      }
      if (LAYER_MUTATORS.has(name) && !isMapEntry) {
        report(node, `${name} is only allowed in map.ts`);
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

// R8: config/layers.yaml and layerPlan.ts must agree, in order.
try {
  const layersYaml = fs.readFileSync(path.join(REPO_ROOT, 'config', 'layers.yaml'), 'utf8');
  const configIds = [...layersYaml.matchAll(/^\s*-\s*id:\s*([A-Za-z0-9_]+)\s*$/gm)].map(
    (match) => match[1],
  );
  const layerPlanText = fs.readFileSync(path.join(SRC, 'map', 'layerPlan.ts'), 'utf8');
  const block = layerPlanText.match(/CONFIG_LAYER_IDS\s*=\s*\[([\s\S]*?)\]\s*as const/);
  const planIds = block ? [...block[1].matchAll(/'([^']+)'/g)].map((match) => match[1]) : [];
  if (!configIds.length || !planIds.length) {
    violations.push('layer plan: could not read config/layers.yaml or CONFIG_LAYER_IDS');
  } else if (configIds.join(',') !== planIds.join(',')) {
    violations.push(
      `layer plan: config ids [${configIds.join(', ')}] != layerPlan ids [${planIds.join(', ')}]`,
    );
  }
} catch (error) {
  violations.push(`layer plan: ${error.message}`);
}

// R14: the AGPL source offer must be present.
try {
  const legal = fs.readFileSync(path.join(SRC, 'lib', 'legal.ts'), 'utf8');
  if (!legal.includes('https://github.com/PatrickMockridge/geocymru')) {
    violations.push('legal.ts: AGPL source URL missing');
  }
  if (!legal.includes('AGPL-3.0-or-later')) {
    violations.push('legal.ts: AGPL-3.0-or-later missing');
  }
  const sidebar = fs.readFileSync(path.join(SRC, 'components', 'Sidebar.tsx'), 'utf8');
  if (!sidebar.includes('footer.source-code')) {
    violations.push('Sidebar.tsx: AGPL source-code control missing');
  }
} catch (error) {
  violations.push(`legal chrome: ${error.message}`);
}

if (violations.length > 0) {
  console.error('UI gate failed:');
  for (const violation of violations) console.error(`  ${violation}`);
  process.exit(1);
}

console.log('UI gate passed.');
