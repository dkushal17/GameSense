/** Minimal stand-in for the browser WebSocket, driven by tests. */
export class FakeSocket {
  static instances: FakeSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;

  constructor(readonly url: string) {
    FakeSocket.instances.push(this);
  }

  static create = (url: string) => new FakeSocket(url) as unknown as WebSocket;

  static get last(): FakeSocket {
    return FakeSocket.instances[FakeSocket.instances.length - 1];
  }

  open() {
    this.onopen?.();
  }

  send(data: unknown) {
    this.onmessage?.({ data: typeof data === "string" ? data : JSON.stringify(data) } as MessageEvent);
  }

  close() {
    if (this.closed) return;
    this.closed = true;
    this.onclose?.();
  }

  error() {
    this.onerror?.();
  }
}
