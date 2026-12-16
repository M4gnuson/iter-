// The worker is loaded on demand, so the main bundle does not include WASM.
export function projectReplay(
  file: File,
  status: (text: string) => void,
  signal: AbortSignal,
): Promise<File> {
  status("Открываем запись в браузере…");
  return new Promise((resolve, reject) => {
    const worker = new Worker(import.meta.env.BASE_URL + "parser/worker.js", {
      type: "module",
    });
    const stop = () => {
      clearTimeout(timer);
      worker.terminate();
      signal.removeEventListener("abort", cancel);
    };
    const fail = (reason: string) => {
      stop();
      reject(Error(reason));
    };
    const cancel = () => fail("Разбор остановлен");
    const timer = setTimeout(
      () => fail("Превышено время разбора. Попробуй на компьютере."),
      240000,
    );
    signal.addEventListener("abort", cancel, { once: true });
    worker.onerror = () =>
      fail(
        "Браузер не смог открыть парсер. Обнови страницу или попробуй на компьютере.",
      );
    worker.onmessage = ({ data }) => {
      if (data.stage) status(data.stage);
      else if (data.error) fail(data.error);
      else {
        stop();
        resolve(data.result);
      }
    };
    worker.postMessage(file);
  });
}
