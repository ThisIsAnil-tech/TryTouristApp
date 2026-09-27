# Architecture

Mobile performs local monitoring. Backend is authoritative for identity, ownership, risk snapshots, SOS persistence, communication state and experiment records. Admin is a presentation layer over authenticated backend APIs. MongoDB stores application and research data; Redis supports rate limiting and ephemeral state.
