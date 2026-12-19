"""Produção de Conteúdo: bots de vídeo e jobs assíncronos."""

from __future__ import annotations

from alembic import op

revision = "0022_content_production"
down_revision = "0021_coupon_radar_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS content_bots (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id UUID NOT NULL REFERENCES tenants(id),
            name TEXT NOT NULL,
            slug TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'paused',
            source_bot_id UUID NOT NULL REFERENCES bots(id) ON DELETE RESTRICT,
            settings JSONB NOT NULL DEFAULT '{}'::jsonb,
            api_key_ciphertext BYTEA,
            api_key_fingerprint TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (owner_id, slug)
        );

        CREATE INDEX IF NOT EXISTS ix_content_bots_owner_status
            ON content_bots (owner_id, status);

        CREATE TABLE IF NOT EXISTS content_video_jobs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id UUID NOT NULL REFERENCES tenants(id),
            content_bot_id UUID NOT NULL REFERENCES content_bots(id) ON DELETE CASCADE,
            source_bot_id UUID NOT NULL REFERENCES bots(id) ON DELETE RESTRICT,
            mirror_inbox_id UUID REFERENCES mirror_inbox(id) ON DELETE SET NULL,
            product_key TEXT NOT NULL,
            product_type TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            source_image_url TEXT,
            prompt_final TEXT NOT NULL DEFAULT '',
            aspect_ratio TEXT NOT NULL DEFAULT '9:16',
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            external_job_id TEXT,
            media_token TEXT,
            idempotency_key TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            error_message TEXT,
            video_path TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            completed_at TIMESTAMPTZ,
            UNIQUE (idempotency_key)
        );

        CREATE INDEX IF NOT EXISTS ix_content_video_jobs_bot_status
            ON content_video_jobs (content_bot_id, status, created_at);

        CREATE INDEX IF NOT EXISTS ix_content_video_jobs_bot_type
            ON content_video_jobs (content_bot_id, product_type, created_at);

        CREATE INDEX IF NOT EXISTS ix_content_video_jobs_owner
            ON content_video_jobs (owner_id, created_at DESC);

        CREATE UNIQUE INDEX IF NOT EXISTS uq_content_video_jobs_bot_product
            ON content_video_jobs (content_bot_id, product_key);
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS content_video_jobs;
        DROP TABLE IF EXISTS content_bots;
        """
    )
