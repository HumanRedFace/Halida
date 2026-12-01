/**
 * Utilitas kecil lintas lapisan. Tanpa state, tanpa efek samping global.
 */

let counter = 0;

export function createId(): string {
  counter += 1;
  return `msg-${Date.now().toString(36)}-${counter.toString(36)}`;
}

export function cn(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
