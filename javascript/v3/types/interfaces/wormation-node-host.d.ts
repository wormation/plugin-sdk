/// <reference path="./wormation-node-types.d.ts" />
declare module 'wormation:node/host@0.3.0' {
  export function log(level: LogLevel, message: string): void;
  /**
   * Host UTC milliseconds since the Unix epoch.
   *
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function nowMs(): bigint;
  /**
   * Evaluate only a declared field at the indicated input position.
   *
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function render(field: string, origin: Source): Json;
  /**
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function httpFetch(req: HttpRequest): HttpResponse;
  /**
   * The host owns the transfer and returns a run-local reference.
   *
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function download(req: HttpRequest): Json;
  /**
   * Transfer an authorized input reference, never arbitrary storage bytes.
   *
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function upload(req: HttpRequest, origin: Source, binaryId: string, metadata: Json): HttpResponse;
  /**
   * Bind a notification to the active run's pending approval.
   *
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function notifyApproval(message: Json): Json;
  export type Json = import('wormation:node/types@0.3.0').Json;
  export type Source = import('wormation:node/types@0.3.0').Source;
  /**
   * # Variants
   *
   * ## `"trace"`
   *
   * ## `"debug"`
   *
   * ## `"info"`
   *
   * ## `"warn"`
   *
   * ## `"error"`
   */
  export type LogLevel = "trace" | "debug" | "info" | "warn" | "error";
  export interface HttpRequest {
    method: string,
    url: string,
    headers: Array<[string, string]>,
    body?: Uint8Array,
    /**
     * Zero requests status only. Host limits always take precedence.
     */
    maxResponseBytes: number,
    timeoutMs: number,
  }
  export interface HttpResponse {
    status: number,
    headers: Array<[string, string]>,
    body: Uint8Array,
  }
}
