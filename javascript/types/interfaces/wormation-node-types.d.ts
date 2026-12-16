declare module 'wormation:node/types@0.2.0' {
  export type Json = string;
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
  }
  export interface PortItems {
    port: string,
    /**
     * A JSON array of objects.
     */
    items: Json,
  }
  export interface Context {
    nodeId: string,
    runId: string,
    runInput: Json,
    config: Json,
    inputs: Array<PortItems>,
    resumed: boolean,
  }
  export type NodeResult = NodeResultOutput | NodeResultSuspend;
  export interface NodeResultOutput {
    tag: 'output',
    val: Array<PortItems>,
  }
  /**
   * An RFC 3339 deadline. The worker releases the run until this time.
   */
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
