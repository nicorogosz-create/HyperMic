class LibraryService:

    def __init__(self, track_repository, music_service):
        self.track_repository = track_repository
        self.music_service = music_service

    def get_all(self):
        return self.track_repository.get_all()

    def count(self):
        return self.track_repository.count()

    def sync_saved_tracks(self, music_source):
        tracks = music_source.get_saved_tracks()
        saved = 0

        for track in tracks:
            if self.music_service.save_track(track) is not None:
                saved += 1

        return saved

