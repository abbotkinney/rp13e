import type { RealtimeChannel, SupabaseClient } from "npm:@supabase/supabase-js@2.89.0";
import { validateRelayedFrame, type RelayedFrame } from "./lweb-frame.ts";

export type LWebRealtimeOptions = {
  /** Exact private topic provisioned in lweb.channel_members, e.g. lweb:mesh:venice-core. */
  topic: string;
  onFrame: (frame: RelayedFrame) => void;
  onStatus?: (status: string, error?: Error) => void;
};

const TOPIC = /^lweb:mesh:[A-Za-z0-9_-]{1,64}$/;

export class LWebRealtimeTransport {
  private channel: RealtimeChannel | null = null;

  constructor(private readonly supabase: SupabaseClient) {}

  async connect(options: LWebRealtimeOptions): Promise<void> {
    if (!TOPIC.test(options.topic)) throw new TypeError("invalid L-Web Realtime topic");
    if (this.channel) await this.disconnect();

    const channel = this.supabase.channel(options.topic, {
      config: {
        private: true,
        broadcast: { ack: true, self: false },
      },
    });

    channel.on("broadcast", { event: "rp13e_frame" }, (message) => {
      try {
        options.onFrame(validateRelayedFrame(message.payload));
      } catch (error) {
        options.onStatus?.("FRAME_REJECTED", error instanceof Error ? error : new Error(String(error)));
      }
    });

    this.channel = channel;
    channel.subscribe((status, error) => options.onStatus?.(status, error ?? undefined));
  }

  async send(frame: RelayedFrame): Promise<"sent_to_realtime"> {
    const checked = validateRelayedFrame(frame);
    if (!this.channel) throw new Error("L-Web Realtime transport is not connected");
    const result = await this.channel.send({
      type: "broadcast",
      event: "rp13e_frame",
      payload: checked,
    });
    if (result !== "ok") throw new Error(`Realtime broadcast failed: ${result}`);
    // This acknowledges relay acceptance, NOT remote RP13E verification or application.
    return "sent_to_realtime";
  }

  async disconnect(): Promise<void> {
    const current = this.channel;
    this.channel = null;
    if (current) await this.supabase.removeChannel(current);
  }
}
