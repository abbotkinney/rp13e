#ifndef RLINK_TRANSPORT_H
#define RLINK_TRANSPORT_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define RLINK_TRANSPORT_ABI_V1 1u
typedef enum { RLINK_TRANSPORT_UNKNOWN=0,RLINK_TRANSPORT_MESHTASTIC=1,
 RLINK_TRANSPORT_RETICULUM_RNODE=2,RLINK_TRANSPORT_DIRECT_SX126X=3,
 RLINK_TRANSPORT_WIFI=4,RLINK_TRANSPORT_ETHERNET=5,RLINK_TRANSPORT_CUSTOM=255
} rlink_transport_kind_t;
enum { RLINK_CAP_OWNS_CHANNEL_ACCESS=1u<<0,RLINK_CAP_LINK_ACK=1u<<1,
 RLINK_CAP_LINK_RETRY=1u<<2,RLINK_CAP_DUPLICATE_FILTER=1u<<3,
 RLINK_CAP_FRAGMENTATION=1u<<4,RLINK_CAP_ROUTE_SELECTION=1u<<5,
 RLINK_CAP_BROADCAST=1u<<6,RLINK_CAP_RSSI_SNR=1u<<7 };
typedef struct { uint16_t abi_version,struct_size;rlink_transport_kind_t kind;
 uint32_t capabilities,max_payload_bytes,nominal_rate_bps,interface_id,channel_access_authority_id;
} rlink_transport_caps_t;
typedef struct { bool valid;int16_t rssi_dbm;int8_t snr_db;uint8_t link_quality_pct;
 uint32_t measured_at_ms,estimated_airtime_us,queue_depth_packets;
} rlink_link_metrics_t;
typedef enum { RLINK_OK=0,RLINK_ERR_INVALID=-1,RLINK_ERR_UNAVAILABLE=-2,
 RLINK_ERR_TOO_LARGE=-3,RLINK_ERR_BUSY=-4,RLINK_ERR_IO=-5,RLINK_ERR_POLICY=-6
} rlink_status_t;
typedef struct { void *context;
 rlink_status_t (*get_capabilities)(void *,rlink_transport_caps_t *);
 rlink_status_t (*send)(void *,const uint8_t *,size_t);
 rlink_status_t (*receive)(void *,uint8_t *,size_t,size_t *);
 rlink_status_t (*get_metrics)(void *,rlink_link_metrics_t *);
} rlink_transport_v1_t;
#ifdef __cplusplus
}
#endif
#endif
