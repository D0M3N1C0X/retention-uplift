// Runs the calculations away from the page, so it stays usable: a hundred trees in five folds take a few seconds.
import { analyse } from "./engine.js";

self.onmessage = ({ data, origin }) => {
  if (origin && origin !== self.location.origin) return;   // only the page that started it
  try {
    self.postMessage({ id: data.id, result: analyse(data.rows, data.config, (share) => self.postMessage({ id: data.id, share })) });
  } catch (err) { self.postMessage({ id: data.id, error: err.message }); }
};
