/// <reference path="./wormation-node-types.d.ts" />
declare module 'wormation:node/node@0.2.0' {
  export function descriptors(): Array<Descriptor>;
  export function outputPorts(kind: string, config: Json): Array<string>;
  /**
   * @throws {NodeError} To return the error of the result, throw it, or an `Error` that has it as its `payload`.
   */
  export function execute(kind: string, ctx: Context): NodeResult;
  export type Context = import('wormation:node/types@0.2.0').Context;
  export type Descriptor = import('wormation:node/types@0.2.0').Descriptor;
  export type Json = import('wormation:node/types@0.2.0').Json;
  export type NodeError = import('wormation:node/types@0.2.0').NodeError;
  export type NodeResult = import('wormation:node/types@0.2.0').NodeResult;
}
