from core.models.track import Track


class MusicService:

    def __init__(self, track_repository):
        self.track_repository = track_repository

    def save_track(self, track: Track):
        if track is None:
            return None

        return self.track_repository.save(track)
