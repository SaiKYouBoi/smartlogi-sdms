from alembic import op
import sqlalchemy as sa

revision = "8f31c6d29a10"
down_revision = "ccc1758f2261"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("creation_date", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.Column("sender_client_id", sa.BigInteger(), nullable=True),
        sa.Column("courier_id", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("sender_client_id", name=op.f("uq_users_sender_client_id")),
        sa.UniqueConstraint("courier_id", name=op.f("uq_users_courier_id")),
        sa.CheckConstraint(
            "role IN ('GESTIONNAIRE', 'LIVREUR', 'CLIENT_EXPEDITEUR')",
            name=op.f("ck_users_role_allowed"),
        ),
        sa.CheckConstraint(
            "(role = 'GESTIONNAIRE' AND sender_client_id IS NULL "
            "AND courier_id IS NULL) OR "
            "(role = 'CLIENT_EXPEDITEUR' AND sender_client_id IS NOT NULL "
            "AND courier_id IS NULL) OR "
            "(role = 'LIVREUR' AND courier_id IS NOT NULL "
            "AND sender_client_id IS NULL)",
            name=op.f("ck_users_role_profile"),
        ),
        sa.ForeignKeyConstraint(
            ["sender_client_id"], ["sender_clients.id"], ondelete="RESTRICT",
            name=op.f("fk_users_sender_client_id_sender_clients"),
        ),
        sa.ForeignKeyConstraint(
            ["courier_id"], ["couriers.id"], ondelete="RESTRICT",
            name=op.f("fk_users_courier_id_couriers"),
        ),
    )
    op.create_index(
        "uq_users_email_normalized", "users", [sa.text("lower(email)")], unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_users_email_normalized", table_name="users")
    op.drop_table("users")