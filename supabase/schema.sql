CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT UNIQUE NOT NULL,
  phone TEXT DEFAULT '',
  pw_hash TEXT NOT NULL,
  pw_salt TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'apprenant',
  status TEXT NOT NULL DEFAULT 'actif',
  bio TEXT DEFAULT '',
  avatar TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS categories (
  id BIGSERIAL PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  icon TEXT DEFAULT 'layers',
  position INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS courses (
  id BIGSERIAL PRIMARY KEY,
  title TEXT NOT NULL,
  subtitle TEXT DEFAULT '',
  description TEXT DEFAULT '',
  objectives TEXT DEFAULT '',
  category_id BIGINT NOT NULL REFERENCES categories(id),
  instructor_id BIGINT NOT NULL REFERENCES users(id),
  price INTEGER DEFAULT 0,
  level TEXT DEFAULT 'debutant',
  language TEXT DEFAULT 'Français',
  cover_color INTEGER DEFAULT 0,
  cover_url TEXT DEFAULT '',
  status TEXT DEFAULT 'brouillon',
  review_note TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sections (
  id BIGSERIAL PRIMARY KEY,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  position INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS lessons (
  id BIGSERIAL PRIMARY KEY,
  section_id BIGINT NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  type TEXT DEFAULT 'texte',
  content TEXT DEFAULT '',
  duration INTEGER DEFAULT 0,
  position INTEGER DEFAULT 0,
  is_preview INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS enrollments (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  status TEXT NOT NULL,
  amount INTEGER DEFAULT 0,
  commission_pct INTEGER DEFAULT 20,
  method TEXT DEFAULT '',
  reference TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  UNIQUE(user_id, course_id)
);
CREATE TABLE IF NOT EXISTS progress (
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lesson_id BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  PRIMARY KEY(user_id, lesson_id)
);
CREATE TABLE IF NOT EXISTS reviews (
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL,
  comment TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  PRIMARY KEY(user_id, course_id)
);
CREATE TABLE IF NOT EXISTS quizzes (
  course_id BIGINT PRIMARY KEY REFERENCES courses(id) ON DELETE CASCADE,
  pass_score INTEGER DEFAULT 70,
  questions TEXT DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  score INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS certificates (
  code TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  UNIQUE(user_id, course_id)
);
CREATE TABLE IF NOT EXISTS payouts (
  id BIGSERIAL PRIMARY KEY,
  instructor_id BIGINT NOT NULL REFERENCES users(id),
  amount INTEGER NOT NULL,
  note TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS media (
  filename TEXT PRIMARY KEY,
  user_id BIGINT REFERENCES users(id),
  original TEXT,
  size BIGINT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS media_uploads (
  filename TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  original TEXT NOT NULL,
  size BIGINT NOT NULL,
  expires BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_sections ON sections(course_id);
CREATE INDEX IF NOT EXISTS i_lessons ON lessons(section_id);
CREATE INDEX IF NOT EXISTS i_enr_user ON enrollments(user_id);
CREATE INDEX IF NOT EXISTS i_enr_course ON enrollments(course_id);

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE sections ENABLE ROW LEVEL SECURITY;
ALTER TABLE lessons ENABLE ROW LEVEL SECURITY;
ALTER TABLE enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE quizzes ENABLE ROW LEVEL SECURITY;
ALTER TABLE quiz_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE certificates ENABLE ROW LEVEL SECURITY;
ALTER TABLE payouts ENABLE ROW LEVEL SECURITY;
ALTER TABLE settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE media ENABLE ROW LEVEL SECURITY;
ALTER TABLE media_uploads ENABLE ROW LEVEL SECURITY;

INSERT INTO categories(name, icon, position) VALUES
  ('Informatique & Numérique', 'laptop', 1),
  ('Menuiserie & Bois', 'square', 2),
  ('Couture & Mode', 'scissors', 3),
  ('Cuisine & Restauration', 'utensils', 4),
  ('Agriculture & Élevage', 'sprout', 5),
  ('Entrepreneuriat & Gestion', 'trend', 6),
  ('Électricité & Mécanique', 'wrench', 7),
  ('Coiffure & Beauté', 'sparkle', 8),
  ('Cordonnerie & Maroquinerie', 'shoe', 9),
  ('Langues & Communication', 'chat', 10),
  ('Marketing digital', 'megaphone', 11),
  ('Art & Artisanat', 'palette', 12)
ON CONFLICT(name) DO NOTHING;
INSERT INTO settings(key, value) VALUES
  ('platform_name', 'Savoir Faso Académie'),
  ('commission_pct', '20'),
  ('mode_test', '1'),
  ('moderation', '1'),
  ('max_video_mb', '500'),
  ('pay_orange', ''),
  ('pay_moov', ''),
  ('pay_wave', ''),
  ('contact_email', 'contact@baobab-academie.bf'),
  ('contact_phone', '')
ON CONFLICT(key) DO NOTHING;

INSERT INTO storage.buckets(id, name, public, file_size_limit)
VALUES ('baobab-media', 'baobab-media', false, 524288000)
ON CONFLICT(id) DO NOTHING;

-- === BATCH 6 INDEXES ===
CREATE INDEX IF NOT EXISTS i_courses_status_cat ON courses(status, category_id);
CREATE INDEX IF NOT EXISTS i_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS i_reviews_course ON reviews(course_id);
CREATE INDEX IF NOT EXISTS i_quiz_attempts_user_course ON quiz_attempts(user_id, course_id);
CREATE UNIQUE INDEX IF NOT EXISTS i_enr_ref_unique
  ON enrollments (UPPER(TRIM(reference)))
  WHERE reference IS NOT NULL AND TRIM(reference) <> '' AND status IN ('en_attente', 'valide');

-- === BATCH 9 DISCUSSIONS & STAFF CHAT ===
CREATE TABLE IF NOT EXISTS discussions (
  id BIGSERIAL PRIMARY KEY,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id BIGINT REFERENCES discussions(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_disc_course ON discussions(course_id, id);

CREATE TABLE IF NOT EXISTS staff_messages (
  id BIGSERIAL PRIMARY KEY,
  instructor_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  sender_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_smsg_inst ON staff_messages(instructor_id, id);

-- === BATCH 11 ADMIN & ANALYTICS ===
CREATE TABLE IF NOT EXISTS page_views (
  id BIGSERIAL PRIMARY KEY,
  day TEXT NOT NULL,
  path TEXT NOT NULL,
  course_id BIGINT REFERENCES courses(id) ON DELETE SET NULL,
  visitor_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_pv_day_path ON page_views(day, path);
CREATE INDEX IF NOT EXISTS i_pv_course_day ON page_views(course_id, day);
ALTER TABLE enrollments ADD COLUMN IF NOT EXISTS reject_reason TEXT DEFAULT '';

-- === BATCH 12 ADMIN PRO ===
CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGSERIAL PRIMARY KEY,
  actor_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
  actor_name TEXT DEFAULT '',
  action TEXT NOT NULL,
  target_type TEXT DEFAULT '',
  target_id TEXT DEFAULT '',
  details TEXT DEFAULT '',
  ip_mask TEXT DEFAULT '',
  ua_short TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_audit_created ON audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS i_audit_actor ON audit_logs(actor_id, id DESC);
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS ip_mask TEXT DEFAULT '';
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS ua_short TEXT DEFAULT '';
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS created_at TEXT DEFAULT '';

-- === BATCH 13 PASSWORD RESET ===
CREATE TABLE IF NOT EXISTS password_resets (
  token_hash TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires BIGINT NOT NULL,
  used_at TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_pr_user ON password_resets(user_id);
