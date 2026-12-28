import { render } from "./guest.js";

export function executionMetadata(origin) {
  const data = JSON.parse(render("$execution", origin));
  if (typeof data?.manual !== "boolean" || typeof data.timezone !== "string"
      || (data.adminUiUrl !== null && typeof data.adminUiUrl !== "string")) {
    throw new Error("Invalid execution metadata");
  }
  return data;
}
