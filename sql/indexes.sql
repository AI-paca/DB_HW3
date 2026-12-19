CREATE INDEX events_parcel_time ON tracking_events (parcel_id, event_time DESC, id DESC);
CREATE INDEX events_warehouse_time ON tracking_events (warehouse_id, event_time DESC, id DESC, parcel_id);
