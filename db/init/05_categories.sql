CREATE TABLE categories (
    category_id SERIAL PRIMARY KEY,
    parent_id   INTEGER,
    name        VARCHAR(100) NOT NULL,
    description TEXT,
    is_deleted  BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT fk_categories_parent FOREIGN KEY (parent_id) REFERENCES categories (category_id) ON DELETE RESTRICT,
    CONSTRAINT chk_categories_not_own_parent CHECK (parent_id <> category_id)
);

CREATE INDEX idx_categories_parent ON categories (parent_id);
CREATE UNIQUE INDEX uq_categories_parent_name
    ON categories (parent_id, name) NULLS NOT DISTINCT
    WHERE NOT is_deleted;