# =============================================================================
# RETRODB - Background Job Services Package
# =============================================================================
# Re-exports the job classes, their singleton instances, and the persistence
# helpers that external code (routes, services) imports as `from services.jobs
# import X`. This is a backward-compat SUBSET, not the full surface: lower-level
# helpers (resolve_terminal_status, shutdown_requested, the singleton-lock
# helpers, etc.) are imported directly from `services.jobs.base` by the job
# modules themselves and are intentionally not re-exported here.
# =============================================================================

# Shared helpers
from services.jobs.base import (
    _get_conn,
    _commit_with_retry,
    _get_ra_credentials,
    _download_psn_trophy_image,
    persist_job_start,
    persist_job_progress,
    persist_job_complete,
    get_interrupted_jobs,
    mark_interrupted_job_failed,
    mark_jobs_interrupted,
    get_recoverable_jobs,
    dismiss_job,
    persist_job_queued,
    remove_queued_job,
)

# Job classes
from services.jobs.bulk_scrape import BulkScrapeJob
from services.jobs.ra_sync import RASyncJob
from services.jobs.ra_refresh import RARefreshJob
from services.jobs.psn_refresh import PSNRefreshJob
from services.jobs.museum import MuseumGenerateJob
from services.jobs.image_resize import ImageResizeJob
from services.jobs.box_build import BoxBuildJob
from services.jobs.webp_migrate import WebPMigrateJob
from services.jobs.platform_sync import SteamSyncJob, XboxSyncJob
from services.jobs.alt_titles_backfill import AltTitlesBackfillJob
from services.jobs.hltb_bulk import HLTBBulkLookupJob
from services.jobs.museum_images import MuseumImageFetchJob
from services.jobs.player_cores import PlayerCoresJob
from services.jobs.ai_fill_bulk import AiFillBulkJob
from services.jobs.mame_names import MameNamesJob
from services.jobs.ss_region_repair import SsRegionRepairJob
from services.jobs.mobygames_catch_up import MobyGamesCatchUpJob
from services.jobs.ra_queue import RAQueue

# =============================================================================
# GLOBAL JOB INSTANCES
# =============================================================================
# These are the singleton instances used throughout the application

bulk_scrape_job = BulkScrapeJob()
ra_sync_job = RASyncJob()
ra_refresh_job = RARefreshJob()
ra_queue = RAQueue(ra_sync_job, ra_refresh_job)
psn_refresh_job = PSNRefreshJob()
museum_generate_job = MuseumGenerateJob()
image_resize_job = ImageResizeJob()
box_build_job = BoxBuildJob()
webp_migrate_job = WebPMigrateJob()
steam_sync_job = SteamSyncJob()
xbox_sync_job = XboxSyncJob()
alt_titles_backfill_job = AltTitlesBackfillJob()
hltb_bulk_job = HLTBBulkLookupJob()
museum_images_job = MuseumImageFetchJob()
player_cores_job = PlayerCoresJob()
ai_fill_bulk_job = AiFillBulkJob()
mame_names_job = MameNamesJob()
ss_region_repair_job = SsRegionRepairJob()
mobygames_catch_up_job = MobyGamesCatchUpJob()

__all__ = [
    # Helpers
    '_get_conn',
    '_commit_with_retry',
    '_get_ra_credentials',
    '_download_psn_trophy_image',
    'persist_job_start',
    'persist_job_progress',
    'persist_job_complete',
    'get_interrupted_jobs',
    'mark_interrupted_job_failed',
    'mark_jobs_interrupted',
    'get_recoverable_jobs',
    'dismiss_job',
    'persist_job_queued',
    'remove_queued_job',
    # Classes
    'BulkScrapeJob',
    'RASyncJob',
    'RARefreshJob',
    'PSNRefreshJob',
    'MuseumGenerateJob',
    'ImageResizeJob',
    'BoxBuildJob',
    'WebPMigrateJob',
    'SteamSyncJob',
    'XboxSyncJob',
    'AltTitlesBackfillJob',
    'HLTBBulkLookupJob',
    'MuseumImageFetchJob',
    'PlayerCoresJob',
    'AiFillBulkJob',
    'MameNamesJob',
    'SsRegionRepairJob',
    'MobyGamesCatchUpJob',
    'RAQueue',
    # Singleton instances
    'bulk_scrape_job',
    'ra_sync_job',
    'ra_refresh_job',
    'ra_queue',
    'psn_refresh_job',
    'museum_generate_job',
    'image_resize_job',
    'box_build_job',
    'webp_migrate_job',
    'steam_sync_job',
    'xbox_sync_job',
    'alt_titles_backfill_job',
    'hltb_bulk_job',
    'museum_images_job',
    'player_cores_job',
    'ai_fill_bulk_job',
    'mame_names_job',
    'ss_region_repair_job',
    'mobygames_catch_up_job',
]
