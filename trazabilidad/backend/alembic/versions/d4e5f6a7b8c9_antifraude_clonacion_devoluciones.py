"""antifraud: clone detection (CU-040) and return verification (CU-041)

Revision ID: d4e5f6a7b8c9
Revises: c7d8e9f0a1b2
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, Sequence[str], None] = 'c7d8e9f0a1b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE cannot run inside a transaction block on older PostgreSQL.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE tipo_alerta_enum ADD VALUE IF NOT EXISTS 'clonacion_dispositivo'")
        op.execute("ALTER TYPE tipo_alerta_enum ADD VALUE IF NOT EXISTS 'fraude_devolucion'")
        op.execute("ALTER TYPE estado_unidad_enum ADD VALUE IF NOT EXISTS 'en_revision'")

    # CU-041: optional invoice number to look up a sale (additive, no backfill).
    op.add_column('venta', sa.Column('numerofactura', sa.String(length=40), nullable=True))
    op.create_index(
        'uq_venta_tenant_numerofactura', 'venta', ['idtenant', 'numerofactura'],
        unique=True, postgresql_where=sa.text('numerofactura IS NOT NULL'),
    )

    # CU-040: one review per suspicious identifier of a unit.
    op.create_table(
        'revisionclonacion',
        sa.Column('idrevision', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('idtenant', sa.Integer(), sa.ForeignKey('tenant.idtenant'), nullable=False),
        sa.Column('idunidad', sa.Integer(), sa.ForeignKey('unidadproducto.idunidad', ondelete='CASCADE'), nullable=False),
        sa.Column('idalerta', sa.Integer(), sa.ForeignKey('alerta.idalerta', ondelete='SET NULL'), nullable=True),
        sa.Column('tipoidentificador', sa.String(length=20), nullable=False),
        sa.Column('valoridentificador', sa.String(length=100), nullable=False),
        sa.Column('coincidenciasmismaempresa', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('coincidenciasotrasempresas', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('registrosblockchain', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estadoanteriorunidad', sa.String(length=20), nullable=True),
        sa.Column('estado', sa.String(length=20), nullable=False, server_default='pendiente'),
        sa.Column('observacion', sa.Text(), nullable=True),
        sa.Column('idusuarioresolutor', sa.Integer(), sa.ForeignKey('usuario.idusuario'), nullable=True),
        sa.Column('fechadeteccion', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('fecharesolucion', sa.DateTime(), nullable=True),
        sa.CheckConstraint("tipoidentificador IN ('numeroserie','imei','eid')", name='ck_revisionclonacion_tipo'),
        sa.CheckConstraint("estado IN ('pendiente','clon_confirmado','descartado')", name='ck_revisionclonacion_estado'),
    )
    op.create_index('ix_revisionclonacion_tenant_estado', 'revisionclonacion', ['idtenant', 'estado'])
    op.create_index('ix_revisionclonacion_unidad', 'revisionclonacion', ['idunidad'])

    # CU-041: every identifier check of a returned device is kept for traceability.
    op.create_table(
        'verificaciondevolucion',
        sa.Column('idverificacion', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('idtenant', sa.Integer(), sa.ForeignKey('tenant.idtenant'), nullable=False),
        sa.Column('idventa', sa.Integer(), sa.ForeignKey('venta.idventa'), nullable=False),
        sa.Column('idunidad', sa.Integer(), sa.ForeignKey('unidadproducto.idunidad'), nullable=False),
        sa.Column('iddevolucion', sa.Integer(), sa.ForeignKey('devolucion.iddevolucion', ondelete='SET NULL'), nullable=True),
        sa.Column('numeroserieingresado', sa.String(length=100), nullable=False),
        sa.Column('imeiingresado', sa.String(length=50), nullable=True),
        sa.Column('coincide', sa.Boolean(), nullable=False),
        sa.Column('detalle', sa.Text(), nullable=True),
        sa.Column('idalerta', sa.Integer(), sa.ForeignKey('alerta.idalerta', ondelete='SET NULL'), nullable=True),
        sa.Column('idusuario', sa.Integer(), sa.ForeignKey('usuario.idusuario'), nullable=True),
        sa.Column('fechaverificacion', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_verificaciondevolucion_venta_unidad', 'verificaciondevolucion', ['idventa', 'idunidad'])


def downgrade() -> None:
    op.drop_index('ix_verificaciondevolucion_venta_unidad', table_name='verificaciondevolucion')
    op.drop_table('verificaciondevolucion')
    op.drop_index('ix_revisionclonacion_unidad', table_name='revisionclonacion')
    op.drop_index('ix_revisionclonacion_tenant_estado', table_name='revisionclonacion')
    op.drop_table('revisionclonacion')
    op.drop_index('uq_venta_tenant_numerofactura', table_name='venta')
    op.drop_column('venta', 'numerofactura')
    # PostgreSQL cannot drop enum values; the added values stay unused.
