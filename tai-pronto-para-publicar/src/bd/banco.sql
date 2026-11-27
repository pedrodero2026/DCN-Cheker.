-- Verificador de DCNs: script de criação das tabelas (PostgreSQL).
-- Gerado a partir de app/models.py. A aplicação também cria as tabelas sozinha na inicialização.

CREATE TABLE users (
    id SERIAL NOT NULL,
    name VARCHAR(70) NOT NULL,
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE analyses (
    id VARCHAR(36) NOT NULL,
    user_id INTEGER NOT NULL,
    filename VARCHAR(255) NOT NULL,
    file_ext VARCHAR(5) NOT NULL,
    file_size INTEGER NOT NULL,
    reference VARCHAR(30) NOT NULL,
    model VARCHAR(60) NOT NULL,
    truncated BOOLEAN NOT NULL,
    question_count INTEGER NOT NULL,
    score INTEGER NOT NULL,
    summary TEXT NOT NULL,
    recommendations JSON NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT ck_analyses_score_range CHECK (score >= 0 AND score <= 100),
    CONSTRAINT ck_analyses_file_ext CHECK (file_ext IN ('PDF', 'DOCX')),
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_analyses_user_created ON analyses (user_id, created_at);

CREATE TABLE question_results (
    id SERIAL NOT NULL,
    analysis_id VARCHAR(36) NOT NULL,
    position INTEGER NOT NULL,
    label VARCHAR(20) NOT NULL,
    prompt TEXT NOT NULL,
    status VARCHAR(10) NOT NULL,
    axis VARCHAR(30) NOT NULL,
    cognitive_level VARCHAR(20) NOT NULL,
    competences JSON NOT NULL,
    justification TEXT NOT NULL,
    suggestion TEXT NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT ck_question_results_status CHECK (status IN ('good', 'partial', 'low')),
    FOREIGN KEY(analysis_id) REFERENCES analyses (id) ON DELETE CASCADE
);

CREATE INDEX ix_question_results_analysis_id ON question_results (analysis_id);

