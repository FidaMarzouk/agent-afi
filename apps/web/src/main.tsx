import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { MotionConfig } from "framer-motion";
import "./index.css";
import App from "./App";
import { initTheme } from "./theme";

initTheme(); // avant le rendu : pas de flash de thème (aucun script en ligne, CSP stricte)
createRoot(document.getElementById("root")!).render(
  <StrictMode><MotionConfig reducedMotion="user"><App /></MotionConfig></StrictMode>,
);
