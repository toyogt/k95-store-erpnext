from k95_store import schema


def after_install():
	schema.run()


def before_migrate():
	from k95_store.store.migrate import rename_store_debit_note, snapshot_gate_photos

	rename_store_debit_note()
	snapshot_gate_photos()


def after_migrate():
	from k95_store.store.migrate import backfill_gate_links, clear_gate_photo_snapshot, restore_gate_photos

	restore_gate_photos()
	schema.run()
	backfill_gate_links()
	clear_gate_photo_snapshot()
