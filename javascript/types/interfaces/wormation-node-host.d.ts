declare module 'wormation:node/host@0.2.0' {
  export function log(level: LogLevel, message: string): void;
  /**
   * @throws {Error & { payload: string }} The error of the result, as the `payload` of the thrown error.
   */
  export function httpFetch(req: HttpRequest): HttpResponse;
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
  }
  export interface HttpResponse {
    status: number,
    headers: Array<[string, string]>,
    body: Uint8Array,
  }
}
