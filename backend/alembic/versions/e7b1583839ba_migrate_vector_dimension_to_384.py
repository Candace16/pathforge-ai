"""migrate_vector_dimension_to_384

Revision ID: e7b1583839ba
Revises: 001
Create Date: 2026-08-26 00:28:10.478228

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


# revision identifiers, used by Alembic.
revision: str = 'e7b1583839ba'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Drop existing HNSW index
    op.execute("DROP INDEX IF EXISTS idx_resources_embedding")
    
    # 2. Drop the existing 1536-dimensional column
    op.drop_column('resources', 'embedding')
    
    # 3. Add the new 384-dimensional column
    op.add_column('resources', sa.Column('embedding', Vector(384), nullable=True))
    
    # 4. Recreate the HNSW index using vector_cosine_ops
    op.execute("""
        CREATE INDEX idx_resources_embedding 
        ON public.resources 
        USING hnsw (embedding vector_cosine_ops)
    """)


def downgrade() -> None:
    # 1. Drop existing HNSW index
    op.execute("DROP INDEX IF EXISTS idx_resources_embedding")
    
    # 2. Drop the 384-dimensional column
    op.drop_column('resources', 'embedding')
    
    # 3. Add the old 1536-dimensional column
    op.add_column('resources', sa.Column('embedding', Vector(1536), nullable=True))
    
    # 4. Recreate the HNSW index
    op.execute("""
        CREATE INDEX idx_resources_embedding 
        ON public.resources 
        USING hnsw (embedding vector_cosine_ops)
    """)
