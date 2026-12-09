package org.venicemesh.rp13e

/**
 * Incremental Meshtastic serial framing decoder.
 *
 * Wire frame: 0x94 0xC3, unsigned 16-bit big-endian payload length, payload bytes.
 * This extracts protobuf payloads only; protobuf decoding/authentication is a later layer.
 */
internal class MeshtasticSerialFramer(private val maxPayload: Int = 4096) {
    private val pending = ArrayList<Byte>()

    @Synchronized
    fun feed(bytes: ByteArray, count: Int): List<ByteArray> {
        for (i in 0 until count) pending.add(bytes[i])
        val frames = ArrayList<ByteArray>()

        while (true) {
            var sync = -1
            for (i in 0 until pending.size - 1) {
                if ((pending[i].toInt() and 0xff) == 0x94 &&
                    (pending[i + 1].toInt() and 0xff) == 0xC3) {
                    sync = i
                    break
                }
            }
            if (sync < 0) {
                val keep = if (pending.lastOrNull()?.toInt()?.and(0xff) == 0x94) 1 else 0
                while (pending.size > keep) pending.removeAt(0)
                break
            }
            repeat(sync) { pending.removeAt(0) }
            if (pending.size < 4) break

            val length = ((pending[2].toInt() and 0xff) shl 8) or
                (pending[3].toInt() and 0xff)
            if (length <= 0 || length > maxPayload) {
                pending.removeAt(0)
                continue
            }
            if (pending.size < length + 4) break

            val payload = ByteArray(length) { pending[it + 4] }
            frames.add(payload)
            repeat(length + 4) { pending.removeAt(0) }
        }
        return frames
    }

    @Synchronized
    fun reset() = pending.clear()
}
