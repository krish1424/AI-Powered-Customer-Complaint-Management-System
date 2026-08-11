"""initial complaint qms schema"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("complaints", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("complaint_number", sa.String(32), nullable=False, unique=True), sa.Column("complaint_source", sa.String(50)), sa.Column("customer_name", sa.String(255)), sa.Column("product_name", sa.String(255)), sa.Column("product_strength", sa.String(100)), sa.Column("batch_number", sa.String(100)), sa.Column("manufacturing_date", sa.Date()), sa.Column("expiry_date", sa.Date()), sa.Column("quantity_affected", sa.String(100)), sa.Column("complaint_date", sa.Date()), sa.Column("description", sa.Text(), nullable=False), sa.Column("severity", sa.String(20)), sa.Column("priority", sa.String(20)), sa.Column("risk_score", sa.Integer()), sa.Column("risk_level", sa.String(20)), sa.Column("category", sa.String(100)), sa.Column("status", sa.String(30), nullable=False, server_default="OPEN"), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_complaints_product_name", "complaints", ["product_name"])
    op.create_index("ix_complaints_batch_number", "complaints", ["batch_number"])
    op.create_table("complaint_analysis", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id"), unique=True), sa.Column("completeness_score", sa.Integer(), nullable=False), sa.Column("missing_fields", sa.JSON(), nullable=False), sa.Column("risk_reasons", sa.JSON(), nullable=False), sa.Column("duplicate_matches", sa.JSON(), nullable=False), sa.Column("root_causes", sa.JSON(), nullable=False), sa.Column("capa_recommendations", sa.JSON(), nullable=False), sa.Column("summary", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_table("complaint_documents", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id")), sa.Column("filename", sa.String(255), nullable=False), sa.Column("file_type", sa.String(100), nullable=False), sa.Column("extracted_text", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))

def downgrade():
    op.drop_table("complaint_documents"); op.drop_table("complaint_analysis"); op.drop_table("complaints")
