import { fileURLToPath } from "node:url";

export const witPath = fileURLToPath(new URL("../wit/", import.meta.url));
export const witV3Path = fileURLToPath(new URL("../wit-v3/", import.meta.url));
