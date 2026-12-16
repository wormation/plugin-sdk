import { fileURLToPath } from "node:url";

export const witPath = fileURLToPath(new URL("../wit/", import.meta.url));
