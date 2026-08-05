-- ==========================================================
-- AI Chatbot Application - MySQL Database Schema
-- ==========================================================

CREATE DATABASE IF NOT EXISTS ai_chatbot_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ai_chatbot_db;

-- ---------- USERS ----------
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    logo_path VARCHAR(255) DEFAULT NULL,
    theme_preference ENUM('system','light','dark') NOT NULL DEFAULT 'system',
    reset_token_hash VARCHAR(255) DEFAULT NULL,
    reset_token_expires DATETIME DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------- CONVERSATIONS ----------
CREATE TABLE IF NOT EXISTS conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(200) NOT NULL DEFAULT 'New Chat',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------- MESSAGES ----------
CREATE TABLE IF NOT EXISTS messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    role ENUM('user', 'assistant') NOT NULL,
    content TEXT NOT NULL,
    feedback ENUM('up', 'down') DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Helpful indexes for reporting/analytics queries
CREATE INDEX idx_conversations_user ON conversations(user_id);
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_created ON messages(created_at);

-- ----------------------------------------------------------------------
-- Migrating an existing database (already ran this file before)?
-- Just run these lines instead of dropping anything:
--
--   ALTER TABLE messages ADD COLUMN feedback ENUM('up','down') DEFAULT NULL;
--   ALTER TABLE users ADD COLUMN reset_token_hash VARCHAR(255) DEFAULT NULL;
--   ALTER TABLE users ADD COLUMN reset_token_expires DATETIME DEFAULT NULL;
-- ----------------------------------------------------------------------
