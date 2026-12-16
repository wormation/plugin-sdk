declare module 'wormation:node/types@0.3.0' {
  export type Json = string;
  /**
   * # Variants
   *
   * ## `"clock"`
   *
   * ## `"expressions"`
   *
   * ## `"http"`
   *
   * ## `"batch"`
   *
   * Single-main-input execution in bounded chunks on one instance.
   * ## `"binary-download"`
   *
   * ## `"binary-upload"`
   *
   * ## `"approval"`
   */
  export type Capability = "clock" | "expressions" | "http" | "batch" | "binary-download" | "binary-upload" | "approval";
  export interface Descriptor {
    kind: string,
    displayName: string,
    category: string,
    description: string,
    icon: string,
    inputs: Array<string>,
    outputs: Array<string>,
    dynamicOutputs: boolean,
    configSchema: Json,
    /**
     * Immutable per exported kind, never a workflow parameter.
     */
    automaticRetry: boolean,
    /**
     * Requirements, not grants. Must match the signed manifest.
     */
    requires: Array<Capability>,
  }
  export interface PortItems {
    port: string,
    /**
     * A JSON array of objects.
     */
    items: Json,
  }
  export interface BatchWindow {
    /**
     * Original index of the first item in this chunk.
     */
    offset: number,
    /**
     * Size of the entire main input, including this chunk.
     */
    total: number,
  }
  export interface Context {
    nodeId: string,
    runId: string,
    /**
     * Only present for kinds declaring batch. Use render for run data.
     */
    batch?: BatchWindow,
    config: Json,
    inputs: Array<PortItems>,
    resumed: boolean,
    collectItemErrors: boolean,
  }
  export interface Source {
    port: string,
    /**
     * Zero-based index within the original input port.
     */
    index: number,
  }
  export interface OutputItem {
    port: string,
    item: Json,
    origin?: Source,
  }
  export interface ItemError {
    origin: Source,
    message: string,
  }
  export type Outcome = OutcomeItem | OutcomeFailure;
  export interface OutcomeItem {
    tag: 'item',
    val: OutputItem,
  }
  export interface OutcomeFailure {
    tag: 'failure',
    val: ItemError,
  }
  export type NodeResult = NodeResultOutput | NodeResultSuspend;
  export interface NodeResultOutput {
    tag: 'output',
    val: Array<Outcome>,
  }
  export interface NodeResultSuspend {
    tag: 'suspend',
    val: string,
  }
  export type NodeError = NodeErrorConfig | NodeErrorExecution;
  export interface NodeErrorConfig {
    tag: 'config',
    val: string,
  }
  export interface NodeErrorExecution {
    tag: 'execution',
    val: string,
  }
}
