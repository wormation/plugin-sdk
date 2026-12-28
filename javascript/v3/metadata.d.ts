/// <reference path="./types/plugin-v3.d.ts" />
import type { Source } from "wormation:node/types@0.3.0";

export interface ExecutionMetadata {
  readonly adminUiUrl: string | null;
  readonly manual: boolean;
  readonly timezone: string;
}

export function executionMetadata(origin: Source): ExecutionMetadata;
