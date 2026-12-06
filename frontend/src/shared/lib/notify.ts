/** Desktop notifications (P6.2): only when the user opted in, allowed them, and is not looking at the tab. */
export function canNotify(): boolean {
  return typeof window !== "undefined" && "Notification" in window;
}

export function notifyIfHidden(opted: boolean, title: string, body: string, tag: string): boolean {
  if (!opted || !canNotify() || document.visibilityState !== "hidden" || Notification.permission !== "granted") return false;
  new Notification(title, { body, tag });
  return true;
}

/** Asks for permission; true once granted. */
export async function askNotify(): Promise<boolean> {
  if (!canNotify()) return false;
  if (Notification.permission === "granted") return true;
  return (await Notification.requestPermission()) === "granted";
}
