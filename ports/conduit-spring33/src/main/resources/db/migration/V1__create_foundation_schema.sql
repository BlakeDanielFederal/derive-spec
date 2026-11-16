-- Foundation schema ported from the legacy db/schema.rb (version 2023_01_06_035813).
-- Table and column names are kept exactly as in the legacy schema.

CREATE TABLE users (
    id              bigserial PRIMARY KEY,
    username        varchar,
    email           varchar,
    password_digest varchar,
    image           varchar,
    bio             text,
    created_at      timestamp(6),
    updated_at      timestamp(6)
);

CREATE TABLE articles (
    id          bigserial PRIMARY KEY,
    title       varchar,
    slug        varchar,
    description varchar,
    body        text,
    user_id     bigint,
    created_at  timestamp(6),
    updated_at  timestamp(6)
);

CREATE TABLE tags (
    id         bigserial PRIMARY KEY,
    name       varchar,
    created_at timestamp(6),
    updated_at timestamp(6)
);

CREATE TABLE comments (
    id         bigserial PRIMARY KEY,
    body       text,
    article_id bigint,
    user_id    bigint,
    created_at timestamp(6),
    updated_at timestamp(6)
);

CREATE TABLE followers (
    id           bigserial PRIMARY KEY,
    follower_id  bigint,
    following_id bigint
);

CREATE TABLE articles_tags (
    article_id bigint,
    tag_id     bigint
);

CREATE TABLE articles_users (
    article_id bigint,
    user_id    bigint
);
