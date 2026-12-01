-- Kebijakan akses data (Dokumen Desain Subbab 10.3): hak akses minimum per peran.
CREATE ROLE role_engineer NOLOGIN;
CREATE ROLE role_steward  NOLOGIN;
CREATE ROLE role_analyst  NOLOGIN;
CREATE ROLE role_viewer   NOLOGIN;

GRANT ALL ON SCHEMA raw, stg, dwh, meta TO role_engineer;
GRANT ALL ON ALL TABLES    IN SCHEMA raw, stg, dwh, meta TO role_engineer;
GRANT ALL ON ALL SEQUENCES IN SCHEMA raw, stg, dwh, meta TO role_engineer;

GRANT USAGE ON SCHEMA raw, stg, dwh, meta TO role_steward;
GRANT SELECT ON ALL TABLES IN SCHEMA raw, stg, dwh TO role_steward;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA meta TO role_steward;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA meta TO role_steward;

GRANT USAGE ON SCHEMA dwh, meta TO role_analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA dwh, meta TO role_analyst;

GRANT USAGE ON SCHEMA dwh TO role_viewer;
GRANT SELECT ON dwh.v_kpi_ringkasan, dwh.v_beban_wilayah, dwh.v_platform,
                dwh.v_kategori, dwh.v_konsentrasi_penjual TO role_viewer;
