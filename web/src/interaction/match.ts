// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

/**
 * Exhaustive elimination helpers.
 *
 * `assertNever` is the type-level gate: if a tagged union gains a variant and a
 * switch is not updated, the argument is no longer `never` and compilation
 * fails. `match` is the expression form for `{ type }` unions.
 */

export function assertNever(value: never, message = 'Unhandled variant'): never {
  throw new Error(`${message}: ${JSON.stringify(value)}`);
}

export function match<T extends { readonly type: string }, R>(
  value: T,
  cases: { readonly [K in T['type']]: (variant: Extract<T, { type: K }>) => R },
): R {
  const handler = cases[value.type as T['type']];
  return handler(value as Extract<T, { type: T['type'] }>);
}
