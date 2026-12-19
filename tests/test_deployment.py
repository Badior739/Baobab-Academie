import os
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import app
import server


class SupabaseUploadTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "SUPABASE_URL": "https://project.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "test-key",
            "SUPABASE_STORAGE_BUCKET": "baobab-media",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def context(self, query):
        return SimpleNamespace(query=query, user={"id": 17})

    def test_upload_initialization_returns_signed_url_and_reserves_name(self):
        query = {"kind": "video", "name": "cours.mp4", "size": "4096"}
        with patch.object(server, "setting", return_value="500"), \
             patch.object(server, "ex") as execute, \
             patch.object(server, "storage_api", return_value={"token": "upload-token"}) as storage:
            result = server.api_upload(self.context(query))

        self.assertTrue(result["directUpload"])
        self.assertTrue(re.fullmatch(r"lec_[0-9a-f]{20}\.mp4", result["filename"]))
        self.assertIn("/storage/v1/object/upload/sign/baobab-media/", result["uploadUrl"])
        self.assertIn("token=upload-token", result["uploadUrl"])
        execute.assert_called_once()
        storage.assert_called_once()

    def test_upload_completion_checks_owner_reservation(self):
        fname = "lec_" + "a" * 20 + ".pdf"
        pending = {"original": "cours.pdf", "size": 20}
        with patch.object(server, "setting", return_value="500"), \
             patch.object(server, "q1", return_value=pending) as query, \
             patch.object(server, "ex") as execute, \
             patch.object(server, "storage_object_size", return_value=20):
            result = server.api_upload(self.context({
                "kind": "document", "name": "cours.pdf", "complete": fname,
            }))

        self.assertEqual(result["url"], "/media/" + fname)
        self.assertEqual(query.call_args.args[1][1], 17)
        self.assertEqual(execute.call_count, 2)

    def test_upload_completion_rejects_size_mismatch(self):
        fname = "lec_" + "a" * 20 + ".pdf"
        pending = {"original": "cours.pdf", "size": 20}
        with patch.object(server, "setting", return_value="500"), \
             patch.object(server, "q1", return_value=pending), \
             patch.object(server, "ex") as execute, \
             patch.object(server, "storage_object_size", return_value=21), \
             patch.object(server, "storage_api") as storage:
            with self.assertRaises(server.ApiError) as error:
                server.api_upload(self.context({
                    "kind": "document", "name": "cours.pdf", "complete": fname,
                }))
        self.assertEqual(error.exception.status, 400)
        self.assertEqual(execute.call_count, 1)
        storage.assert_called_once()

    def test_upload_completion_rejects_missing_reservation(self):
        with patch.object(server, "setting", return_value="500"), \
             patch.object(server, "q1", return_value=None):
            with self.assertRaises(server.ApiError) as error:
                server.api_upload(self.context({
                    "kind": "document", "name": "cours.pdf",
                    "complete": "lec_" + "a" * 20 + ".pdf",
                }))
        self.assertEqual(error.exception.status, 404)

    def test_postgres_connection_disables_prepared_statements(self):
        connection = Mock()
        psycopg = Mock(connect=Mock(return_value=connection))
        rows = Mock(dict_row=object())
        server.close_db()
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://example"}), \
             patch.dict(sys.modules, {"psycopg": psycopg, "psycopg.rows": rows}):
            self.assertIs(server.db(), connection)
            psycopg.connect.assert_called_once_with(
                "postgresql://example",
                row_factory=rows.dict_row,
                connect_timeout=10,
                prepare_threshold=None,
            )
            server.close_db()

    def test_vercel_config_accepts_aiven_and_postgres_settings(self):
        config = {
            "DATABASE_URL": "postgres://avnadmin:password@service-name.aivencloud.com:12345/defaultdb?sslmode=require",
        }
        self.assertEqual(app.deployment_config_errors(config), [])

    def test_vercel_config_reports_missing_or_invalid_database_url(self):
        config = {
            "DATABASE_URL": "YOUR_DATABASE_URL",
        }
        self.assertEqual(
            app.deployment_config_errors(config),
            ["DATABASE_URL"],
        )

    def test_sql_placeholders_are_adapted_for_postgres(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://example"}):
            self.assertEqual(server._sql("SELECT * FROM users WHERE id=?"), "SELECT * FROM users WHERE id=%s")

    def test_postgres_dsn_drops_supabase_pgbouncer_parameter(self):
        dsn = "postgresql://user:pass@pooler.example:6543/postgres?sslmode=require&pgbouncer=true"
        with patch.dict(os.environ, {"DATABASE_URL": dsn}):
            self.assertEqual(server.postgres_dsn(), "postgresql://user:pass@pooler.example:6543/postgres?sslmode=require")

    def test_aiven_schema_omits_supabase_only_features(self):
        schema_dir = Path(__file__).parents[1] / "aiven"
        scripts = [
            schema_dir / "01-tables.sql",
            schema_dir / "02-tables-and-indexes.sql",
            schema_dir / "03-default-data.sql",
        ]
        schema = "\n".join(path.read_text(encoding="utf-8") for path in scripts)

        self.assertIn("CREATE TABLE IF NOT EXISTS users", schema)
        self.assertIn("CREATE TABLE IF NOT EXISTS media_uploads", schema)
        self.assertNotIn("storage.buckets", schema)
        self.assertNotIn("ENABLE ROW LEVEL SECURITY", schema)
        self.assertTrue(all(len(path.read_text(encoding="utf-8").splitlines()) <= 10 for path in scripts))

    def test_static_paths_do_not_require_database_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(app.missing_configuration("/"), [])
            self.assertEqual(app.missing_configuration("/app.js"), [])
            self.assertEqual(
                app.missing_configuration("/api/config"),
                ["DATABASE_URL"],
            )

    def test_auth_routes_do_not_require_supabase_storage_configuration(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user@example/db"}, clear=True):
            self.assertEqual(app.missing_configuration("/api/auth/login"), [])
            self.assertEqual(app.missing_configuration("/api/me"), [])

    def test_upload_and_media_routes_require_supabase_configuration(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user@example/db"}, clear=True):
            storage = ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"]
            self.assertEqual(app.missing_configuration("/api/upload"), storage)
            self.assertEqual(app.missing_configuration("/media/lec_abc.pdf"), storage)

    def test_postgres_server_startup_does_not_run_sqlite_schema(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://example"}, clear=True), \
             patch.object(server, "db") as database, \
             patch.object(server, "seed") as seed:
            server.initialize_database()

        database.assert_not_called()
        seed.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
