-- Foundation schema ported from the legacy db/schema.rb (version 2023_01_06_035813).
-- Table and column names are kept exactly as in the legacy schema.

CREATE TABLE users (
    id              bigserial PRIMARY KEY,
    username        varchar,
    email           varchar,
    password_digest varchar,
    image           varchar,
    bio             text,
    created_at      timestamp(6) NOT NULL, -- RULE-042
    updated_at      timestamp(6) NOT NULL  -- RULE-042
);

CREATE TABLE articles (
    id          bigserial PRIMARY KEY,
    title       varchar,
    slug        varchar,
    description varchar,
    body        text,
    user_id     bigint NOT NULL,                                 -- RULE-012
    created_at  timestamp(6) NOT NULL,                               -- RULE-042
    updated_at  timestamp(6) NOT NULL                                -- RULE-042
);

CREATE TABLE tags (
    id         bigserial PRIMARY KEY,
    name       varchar,
    created_at timestamp(6) NOT NULL, -- RULE-042
    updated_at timestamp(6) NOT NULL  -- RULE-042
);

CREATE TABLE comments (
    id         bigserial PRIMARY KEY,
    body       text,                                              -- nullable: required on create by the model only
    article_id bigint NOT NULL,                                      -- RULE-021
    user_id    bigint NOT NULL,                                      -- RULE-021
    created_at timestamp(6) NOT NULL, -- RULE-042
    updated_at timestamp(6) NOT NULL  -- RULE-042
);

-- RULE-038: both ids explicitly nullable, no foreign keys, no timestamps.
CREATE TABLE followers (
    id           bigserial PRIMARY KEY,
    follower_id  bigint,
    following_id bigint
);

-- RULE-022 / RULE-039: both ids NOT NULL; no id, foreign keys, uniqueness or timestamps (design D5).
-- The malformed legacy index on quoted literals ("index_articles_tags_on_:article_id,_and_:tag_id")
-- is deliberately not carried over.
CREATE TABLE articles_tags (
    article_id bigint NOT NULL,
    tag_id     bigint NOT NULL
);

-- RULE-022 / RULE-040: both ids NOT NULL; no id, foreign keys, uniqueness or timestamps (design D5).
CREATE TABLE articles_users (
    article_id bigint NOT NULL,
    user_id    bigint NOT NULL
);

-- Indexes (legacy names kept).
CREATE UNIQUE INDEX index_users_on_email ON users (email);       -- RULE-011
CREATE UNIQUE INDEX index_users_on_username ON users (username); -- RULE-019
CREATE UNIQUE INDEX index_tags_on_name ON tags (name);           -- RULE-020
CREATE INDEX index_articles_on_slug ON articles (slug);
CREATE INDEX index_articles_on_user_id ON articles (user_id);
CREATE INDEX index_comments_on_article_id ON comments (article_id);
CREATE INDEX index_comments_on_user_id ON comments (user_id);
CREATE INDEX index_followers_on_follower_id ON followers (follower_id);   -- RULE-038
CREATE INDEX index_followers_on_following_id ON followers (following_id); -- RULE-038
CREATE INDEX index_articles_users_on_article_id_and_user_id ON articles_users (article_id, user_id); -- RULE-040, non-unique

-- Foreign keys: no cascade, so deleting a referenced row is blocked (legacy add_foreign_key).
ALTER TABLE articles ADD CONSTRAINT fk_articles_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- RULE-012
ALTER TABLE comments ADD CONSTRAINT fk_comments_article_id FOREIGN KEY (article_id) REFERENCES articles (id); -- RULE-021
ALTER TABLE comments ADD CONSTRAINT fk_comments_user_id FOREIGN KEY (user_id) REFERENCES users (id);          -- RULE-021
