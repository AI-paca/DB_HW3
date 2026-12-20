CREATE INDEX events_parcel_time ON tracking_events (parcel_id, event_time DESC, id DESC);
CREATE INDEX parcels_status ON parcels (status);
CREATE INDEX events_warehouse_parcel ON tracking_events (warehouse_id, parcel_id);
CREATE INDEX events_type_time ON tracking_events (event_type, event_time);
CREATE INDEX events_warehouse_time ON tracking_events (warehouse_id, event_time DESC, id DESC, parcel_id);
