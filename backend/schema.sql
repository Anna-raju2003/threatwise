-- ============================================================================
-- ThreatWise Cybersecurity Awareness Platform - MySQL Database Schema
-- Database: threatwise_db
--
-- How to run in MySQL Workbench:
--   1. Open MySQL Workbench and connect to your local MySQL server.
--   2. File -> Open SQL Script... -> choose this file (schema.sql).
--   3. Click the lightning bolt icon (Execute) to create all tables.
--   4. Optionally run seed.sql afterwards to add starter games and levels.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS threatwise_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE threatwise_db;

-- ----------------------------------------------------------------------------
-- 1. age_groups
-- Stores configurable age group boundaries (e.g., Children 6-12, Teens 13-17).
-- Boundaries can be updated here without rewriting application code.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS age_groups (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    code        VARCHAR(30) NOT NULL,
    label       VARCHAR(50) NOT NULL,
    min_age     SMALLINT UNSIGNED NOT NULL,
    max_age     SMALLINT UNSIGNED NOT NULL,
    description VARCHAR(255) NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_age_groups_code UNIQUE (code),
    CONSTRAINT chk_age_groups_range CHECK (min_age <= max_age)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. users
-- Stores registered user accounts. Passwords are stored ONLY as bcrypt hashes.
-- Supports either date_of_birth or age depending on frontend design.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(30) NOT NULL,
    email         VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    date_of_birth DATE NULL,
    age           TINYINT UNSIGNED NULL,
    age_group_id  INT UNSIGNED NULL,
    total_points  INT UNSIGNED NOT NULL DEFAULT 0,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_users_username UNIQUE (username),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT fk_users_age_group
        FOREIGN KEY (age_group_id) REFERENCES age_groups(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    INDEX idx_users_age_group (age_group_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. revoked_tokens
-- Stores JWT token IDs (jti) that were invalidated on logout.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS revoked_tokens (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    jti        VARCHAR(64) NOT NULL,
    user_id    INT UNSIGNED NULL,
    revoked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NULL,

    CONSTRAINT uq_revoked_tokens_jti UNIQUE (jti),
    CONSTRAINT fk_revoked_tokens_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    INDEX idx_revoked_tokens_expires (expires_at)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. games
-- Stores cybersecurity games. New games can be added anytime as rows here.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS games (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    slug            VARCHAR(80) NOT NULL,
    title           VARCHAR(120) NOT NULL,
    description     TEXT NOT NULL,
    game_type       VARCHAR(50) NOT NULL,   -- e.g., phishing_detective, password_fortress, spot_the_fake
    age_group_id    INT UNSIGNED NOT NULL,
    difficulty      ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'easy',
    icon_name       VARCHAR(60) NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    display_order   INT UNSIGNED NOT NULL DEFAULT 1,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_games_slug UNIQUE (slug),
    CONSTRAINT fk_games_age_group
        FOREIGN KEY (age_group_id) REFERENCES age_groups(id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    INDEX idx_games_age_group_active (age_group_id, is_active),
    INDEX idx_games_type (game_type)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. levels
-- Each game contains multiple ordered levels (level_number: 1, 2, 3, ...).
-- game_format lets each level support different interactive formats.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS levels (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    game_id       INT UNSIGNED NOT NULL,
    level_number  INT UNSIGNED NOT NULL,
    title         VARCHAR(120) NOT NULL,
    description   TEXT NULL,
    game_format   VARCHAR(50) NOT NULL DEFAULT 'quiz', -- quiz, phishing_inspect, scenario, password_check, spot_the_fake, escape_room
    pass_score    TINYINT UNSIGNED NOT NULL DEFAULT 70, -- minimum % required to pass and unlock next level
    max_points    INT UNSIGNED NOT NULL DEFAULT 100,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_levels_game_number UNIQUE (game_id, level_number),
    CONSTRAINT chk_levels_pass_score CHECK (pass_score <= 100),
    CONSTRAINT fk_levels_game
        FOREIGN KEY (game_id) REFERENCES games(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    INDEX idx_levels_game_active (game_id, is_active)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 6. questions
-- Prompts/challenges inside a level. Supports multiple question types.
-- metadata_json holds extra format-specific display data (e.g., fake email
-- headers for Phishing Detective, or URL clues for Spot the Fake).
-- Never store answers inside metadata_json!
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS questions (
    id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    level_id       INT UNSIGNED NOT NULL,
    question_order INT UNSIGNED NOT NULL DEFAULT 1,
    question_type  VARCHAR(40) NOT NULL DEFAULT 'single_choice', -- single_choice, multiple_choice, true_false, short_answer
    prompt         TEXT NOT NULL,
    metadata_json  JSON NULL,
    explanation    TEXT NULL,      -- Revealed ONLY AFTER the user submits an attempt
    points         INT UNSIGNED NOT NULL DEFAULT 25,
    correct_text   VARCHAR(255) NULL, -- Used only for short_answer questions
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_questions_level_order UNIQUE (level_id, question_order),
    CONSTRAINT fk_questions_level
        FOREIGN KEY (level_id) REFERENCES levels(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    INDEX idx_questions_level (level_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 7. question_options
-- Selectable choices for single_choice, multiple_choice, and true_false items.
-- is_correct is strictly internal to the backend and NEVER sent before submit.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS question_options (
    id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    question_id  INT UNSIGNED NOT NULL,
    option_order INT UNSIGNED NOT NULL DEFAULT 1,
    option_text  VARCHAR(500) NOT NULL,
    is_correct   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_question_options_order UNIQUE (question_id, option_order),
    CONSTRAINT fk_options_question
        FOREIGN KEY (question_id) REFERENCES questions(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    INDEX idx_options_question (question_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 8. user_game_progress
-- Tracks each user's overall progress per game separately.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_game_progress (
    id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id           INT UNSIGNED NOT NULL,
    game_id           INT UNSIGNED NOT NULL,
    levels_completed  INT UNSIGNED NOT NULL DEFAULT 0,
    total_points      INT UNSIGNED NOT NULL DEFAULT 0,
    status            ENUM('not_started', 'in_progress', 'completed') NOT NULL DEFAULT 'in_progress',
    last_played_at    DATETIME NULL,
    completed_at      DATETIME NULL,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_user_game UNIQUE (user_id, game_id),
    CONSTRAINT fk_ugp_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_ugp_game
        FOREIGN KEY (game_id) REFERENCES games(id)
        ON DELETE CASCADE,
    INDEX idx_ugp_user (user_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 9. user_level_progress
-- Tracks unlock status, best score, completion, and attempts per user & level.
-- Backend checks this table before allowing access to any level > 1.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_level_progress (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id       INT UNSIGNED NOT NULL,
    game_id       INT UNSIGNED NOT NULL,
    level_id      INT UNSIGNED NOT NULL,
    is_unlocked   BOOLEAN NOT NULL DEFAULT FALSE,
    is_completed  BOOLEAN NOT NULL DEFAULT FALSE,
    best_score    TINYINT UNSIGNED NOT NULL DEFAULT 0,
    attempts_count INT UNSIGNED NOT NULL DEFAULT 0,
    points_earned INT UNSIGNED NOT NULL DEFAULT 0,
    unlocked_at   DATETIME NULL,
    completed_at  DATETIME NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_user_level UNIQUE (user_id, level_id),
    CONSTRAINT fk_ulp_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_ulp_game
        FOREIGN KEY (game_id) REFERENCES games(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_ulp_level
        FOREIGN KEY (level_id) REFERENCES levels(id)
        ON DELETE CASCADE,
    INDEX idx_ulp_user_game (user_id, game_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 10. game_attempts
-- Immutable game history log of every level attempt submitted by a user.
-- submission_key prevents accidental duplicate submissions awarding double points.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS game_attempts (
    id               BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id          INT UNSIGNED NOT NULL,
    game_id          INT UNSIGNED NOT NULL,
    level_id         INT UNSIGNED NOT NULL,
    score_percent    TINYINT UNSIGNED NOT NULL,
    correct_count    INT UNSIGNED NOT NULL DEFAULT 0,
    total_questions  INT UNSIGNED NOT NULL DEFAULT 0,
    is_completed     BOOLEAN NOT NULL DEFAULT FALSE,
    points_earned    INT UNSIGNED NOT NULL DEFAULT 0,
    life_deducted    BOOLEAN NOT NULL DEFAULT FALSE,
    submission_key   VARCHAR(64) NULL,
    submitted_answers JSON NULL,
    attempted_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_attempt_user_submission_key UNIQUE (user_id, submission_key),
    CONSTRAINT fk_attempts_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_attempts_game
        FOREIGN KEY (game_id) REFERENCES games(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_attempts_level
        FOREIGN KEY (level_id) REFERENCES levels(id)
        ON DELETE CASCADE,
    INDEX idx_attempts_user_date (user_id, attempted_at DESC),
    INDEX idx_attempts_user_level (user_id, level_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 11. points_ledger
-- Append-only ledger of points awarded from games.
-- UNIQUE(attempt_id) guarantees the same attempt can NEVER award points twice.
-- Threat Detector NEVER writes to this table.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS points_ledger (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id       INT UNSIGNED NOT NULL,
    game_id       INT UNSIGNED NOT NULL,
    level_id      INT UNSIGNED NOT NULL,
    attempt_id    BIGINT UNSIGNED NOT NULL,
    points        INT NOT NULL,
    reason        VARCHAR(160) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_points_attempt UNIQUE (attempt_id),
    CONSTRAINT fk_points_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_points_game
        FOREIGN KEY (game_id) REFERENCES games(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_points_level
        FOREIGN KEY (level_id) REFERENCES levels(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_points_attempt
        FOREIGN KEY (attempt_id) REFERENCES game_attempts(id)
        ON DELETE CASCADE,
    INDEX idx_points_user_created (user_id, created_at DESC)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 12. user_lives
-- Daily lives tracking.
-- scope_key is 'global' by default (shared across all games).
-- If the team later switches LIVES_SCOPE=per_game in .env, scope_key becomes
-- 'game:<game_id>' without needing any table redesign!
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_lives (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         INT UNSIGNED NOT NULL,
    scope_key       VARCHAR(40) NOT NULL DEFAULT 'global',
    lives_remaining TINYINT UNSIGNED NOT NULL DEFAULT 5,
    max_lives       TINYINT UNSIGNED NOT NULL DEFAULT 5,
    last_reset_at   DATETIME NOT NULL,
    next_reset_at   DATETIME NOT NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_user_lives_scope UNIQUE (user_id, scope_key),
    CONSTRAINT fk_lives_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    INDEX idx_lives_user (user_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- Default configurable age groups (safe to re-run)
-- ----------------------------------------------------------------------------
INSERT INTO age_groups (code, label, min_age, max_age, description)
VALUES
    ('children', 'Children', 6, 12, 'Interactive cyber safety basics for kids.'),
    ('teens',    'Teens',    13, 17, 'Social media, phishing, and gaming safety challenges.'),
    ('adults',   'Adults',   18, 59, 'Workplace security, scams, and digital privacy games.'),
    ('seniors',  'Seniors',  60, 120, 'Practical scam spotting and safe online habits.')
ON DUPLICATE KEY UPDATE
    label = VALUES(label),
    min_age = VALUES(min_age),
    max_age = VALUES(max_age),
    description = VALUES(description);
