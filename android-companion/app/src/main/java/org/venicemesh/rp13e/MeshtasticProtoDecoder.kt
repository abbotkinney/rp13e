package org.venicemesh.rp13e

import meshtastic.FromRadio

/**
 * Decodes the official Meshtastic FromRadio protobuf.
 *
 * The UI intentionally reports only the envelope ID here. Node names, messages,
 * coordinates, and other potentially sensitive fields are not dumped to logs.
 */
internal object MeshtasticProtoDecoder {
    data class Result(val packetId: String)

    fun decode(payload: ByteArray): Result {
        require(payload.isNotEmpty()) { "Empty protobuf payload" }
        val message = FromRadio.ADAPTER.decode(payload)
        return Result(packetId = message.id.toString())
    }
}
