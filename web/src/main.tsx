import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "./app/styles.css";
import "./shared/i18n";
import { Providers } from "./app/providers";

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <Providers />
    </StrictMode>,
  );
}
