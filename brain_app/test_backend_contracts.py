import inspect
import io
import json
import os
import re
import wave
import stat
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from brain_app import providers, debat, media, services, views






class HermesCompressionHistoryRestoreTests(SimpleTestCase):
    def test_not_run_diagnostics_do_not_reopen_the_compressor_panel(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        renderer_start = source.index("function renderCompressionStatus(stats,response={}){")
        renderer_end = source.index("\nfunction estimateTokens", renderer_start)
        renderer = source[renderer_start:renderer_end]
        self.assertIn("reason==='compression_not_run'", renderer)
        self.assertIn("String(stats.mode||'').toLowerCase()==='not_run'", renderer)
        self.assertIn("setCompressionMonitorVisible(false,false);", renderer)
        self.assertIn("return;", renderer)
        self.assertLess(
            renderer.index("setCompressionMonitorVisible(false,false);"),
            renderer.index("setCompressionMonitorVisible(true,false);"),
        )

    def test_history_restore_resets_panel_before_replaying_saved_diagnostics(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        restore_start = source.index("async function openChatConversation(id){")
        restore_end = source.index("\nasync function deleteChatConversation", restore_start)
        restore = source[restore_start:restore_end]
        self.assertIn("resetCompressionStatus('Riwayat dibuka.", restore)
        self.assertIn("if(d.compression)renderCompressionStatus(d.compression", restore)
        reset_start = source.index("function resetCompressionStatus(")
        reset_end = source.index("\nfunction showMediaSearchStatus", reset_start)
        reset = source[reset_start:reset_end]
        self.assertIn("setCompressionMonitorVisible(false,false);", reset)

    def test_compressor_panel_is_hidden_on_fresh_page_load_and_not_persisted_as_activity(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        load_start = source.index("function loadCompressionMonitorPreference(){")
        load_end = source.index("\nloadCompressionMonitorPreference();", load_start)
        loader = source[load_start:load_end]
        self.assertIn("setCompressionMonitorVisible(false,false);", loader)
        self.assertNotIn("localStorage.getItem('sifo-show-compression-monitor')", loader)
        running_start = source.index("function setCompressionRunning(){")
        running_end = source.index("\nfunction setCompressionFailure", running_start)
        self.assertIn("setCompressionMonitorVisible(true,false);", source[running_start:running_end])


class HermesCompressionStatusUiContractTests(SimpleTestCase):
    def test_history_status_never_treats_empty_or_legacy_stats_as_unknown_failure(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("compression_not_run:", source)
        self.assertIn("compression_diagnostics_not_recorded:", source)
        self.assertIn("unknown_mode_safe_default_applied:", source)
        self.assertIn("Kode status compressor belum dikenali", source)
        self.assertNotIn(
            "SIFO mengembalikan status kompresi tanpa keterangan khusus untuk kode ini.",
            source,
        )
        self.assertIn("stats={mode:'not_run',reason:'compression_not_run'", source)


class DirectMediaIntentRoutingTests(SimpleTestCase):
    def test_indonesian_image_requests_bypass_the_ai_provider(self):
        cases = (
            ("arai gambara ayumi hamasaki", {"kind": "image", "query": "ayumi hamasaki"}),
            ("cari gambar ayumi hamasaki", {"kind": "image", "query": "ayumi hamasaki"}),
            ("gambar ayumi hamasaki", {"kind": "image", "query": "ayumi hamasaki"}),
            ("tolong carikan foto Ayumi Hamasaki", {"kind": "image", "query": "Ayumi Hamasaki"}),
            ("show me Ayumi Hamasaki images", {"kind": "image", "query": "Ayumi Hamasaki"}),
        )
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(services.detect_direct_media_search_request(message), expected)

    def test_explanatory_questions_are_not_misrouted_to_media_search(self):
        self.assertIsNone(services.detect_direct_media_search_request("apa itu gambar digital?"))
        self.assertIsNone(services.detect_direct_media_search_request("who is Ayumi Hamasaki?"))

    def test_frontend_and_backend_share_typo_tolerant_media_aliases(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        normalizer_start = source.index("function normalizeDirectMediaSearchText(value){")
        normalizer_end = source.index("\nfunction getDirectMediaSearchKind", normalizer_start)
        normalizer = source[normalizer_start:normalizer_end]
        self.assertIn(".replace(/\\barai\\b/g,'cari')", normalizer)
        self.assertIn(".replace(/\\bgambara\\b/g,'gambar')", normalizer)

        kind_start = source.index("function getDirectMediaSearchKind(value){")
        kind_end = source.index("\nfunction isDirectMediaSearchInput", kind_start)
        kind_detector = source[kind_start:kind_end]
        self.assertIn("['audio'", kind_detector)
        self.assertIn("normalizeDirectMediaSearchText(value)", kind_detector)

        detector_start = source.index("function isDirectMediaSearchInput(")
        detector_end = source.index("\nasync function send(", detector_start)
        detector = source[detector_start:detector_end]
        self.assertIn("podcasts?", detector)
        self.assertIn("listen", detector)
        self.assertIn("normalizeDirectMediaSearchText(value)", detector)
        self.assertEqual(
            services.detect_direct_media_search_request("cari audio Ayumi Hamasaki"),
            {"kind": "audio", "query": "Ayumi Hamasaki"},
        )



class DirectMediaStatusUiContractTests(SimpleTestCase):
    def test_direct_media_uses_ai_progress_and_never_overwrites_hermes_compressor(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn('id="compression-state-eyebrow"', source)
        self.assertIn('id="compression-monitor"', source)
        self.assertIn("AI CONTEXT ENGINE · HERMES", source)
        self.assertNotIn('id="direct-media-status"', source)
        self.assertIn(
            "function showMediaSearchStatus(stage='running',count=0,target=100,kind='image',archived=false,progressRoot=null)",
            source,
        )
        start = source.index("function showMediaSearchStatus(")
        end = source.index("\nfunction setCompressionMonitorVisible", start)
        media_status = source[start:end]
        self.assertIn("renderAiProgress(progressRoot", media_status)
        self.assertNotIn("compressionText(", media_status)
        self.assertNotIn("setCompressionMonitorVisible(", media_status)
        self.assertIn("pending.progress", source)
        self.assertIn("function normalizeDirectMediaSearchText(value)", source)
        self.assertIn(".replace(/\\barai\\b/g,'cari')", source)
        self.assertIn(".replace(/\\bgambara\\b/g,'gambar')", source)
        self.assertGreaterEqual(
            source.count("const text=normalizeDirectMediaSearchText(value);"),
            2,
        )
        self.assertIn(
            "Searching and downloading media directly from the web|Sedang mencari dan mengunduh media langsung dari web",
            source,
        )
        self.assertIn("media_download:", source)
        self.assertIn("Number(d.media_count)||0", source)
        self.assertIn("Downloaded '+resultCount+' of '+targetCount+' requested photos.", media_status)
        self.assertIn("resultCount+' foto telah divalidasi dan disimpan.'", media_status)
        self.assertIn("media_playback:", source)
        self.assertIn("sifo-media-download", source)
        self.assertIn("searchParams.set('download','1')", source)
        self.assertIn("odysee.com", source)
        self.assertIn("sifo-audio-embed", source)
        self.assertIn("videos/embed", source)
        self.assertIn("audio=alt.match", source)
        self.assertIn("sifo-audio-gallery", source)
        self.assertIn("media_playback:", source)
        self.assertIn("function normalizeDirectMediaSearchText(value)", source)


class DirectMediaResultRoutingTests(SimpleTestCase):
    def test_audio_search_result_is_returned_without_entering_ai(self):
        audio_markdown = "![audio: YouTube | Ayumi track](https://www.youtube.com/embed/AbCdEf12345)"
        with patch.object(views, "tool_audio_search", return_value=audio_markdown) as search, \
             patch.object(views, "proses_chat_ai") as ai:
            result = views._build_direct_media_result(
                {"kind": "audio", "query": "Ayumi Hamasaki"},
                language="id",
            )
        search.assert_called_once_with("Ayumi Hamasaki", max_results=12)
        ai.assert_not_called()
        self.assertTrue(result["media_only"])
        self.assertEqual(result["media_kind"], "audio")
        self.assertEqual(result["media_count"], 1)
        self.assertIn("![audio:", result["jawaban"])

class DirectMediaSearchRankingTests(SimpleTestCase):
    def test_video_search_ranks_matching_titles_and_drops_unrelated_results(self):
        ddgs = Mock()
        ddgs.videos.return_value = [
            {
                "title": "A random unrelated gaming clip",
                "href": "https://www.youtube.com/watch?v=UnrelA12345",
                "description": "Gameplay highlights",
            },
            {
                "title": "Ayumi Hamasaki - Voyage (Official Music Video)",
                "href": "https://www.youtube.com/watch?v=AbCdEf12345",
                "description": "Official Ayumi Hamasaki music video",
            },
        ]
        ddgs.text.return_value = []

        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_embed_is_available", return_value=True
        ):
            result = services.tool_video_search("Ayumi Hamasaki", max_results=5)

        self.assertTrue(result.startswith("![video: YouTube | Ayumi Hamasaki - Voyage"))
        self.assertNotIn("unrelated gaming clip", result)

    def test_audio_search_uses_the_same_relevance_ranking(self):
        ddgs = Mock()
        ddgs.videos.return_value = [
            {
                "title": "Unrelated podcast episode",
                "href": "https://www.youtube.com/watch?v=UnrelA12345",
                "description": "A different topic",
            },
            {
                "title": "Ayumi Hamasaki - M (Live)",
                "href": "https://www.youtube.com/watch?v=AbCdEf12345",
                "description": "Ayumi Hamasaki live audio",
            },
        ]
        ddgs.text.return_value = []

        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_embed_is_available", return_value=True
        ):
            result = services.tool_audio_search("Ayumi Hamasaki", max_results=5)

        self.assertTrue(result.startswith("![audio: YouTube | Ayumi Hamasaki - M"))
        self.assertNotIn("Unrelated podcast", result)


class SingleActiveInlineMediaPlayerTests(SimpleTestCase):
    def test_video_and_audio_load_only_after_click_and_share_one_player(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")

        renderer_start = source.index("function appendInlineMarkdown(parent,source){")
        renderer_end = source.index("\nlet articleRenderSequence=0;", renderer_start)
        renderer = source[renderer_start:renderer_end]
        self.assertIn("n=document.createElement('button')", renderer)
        self.assertIn("n.dataset.mediaUrl=h", renderer)
        self.assertIn("posterField=meta.find(part=>part.startsWith('poster='))", renderer)
        self.assertIn("n.dataset.mediaSource=sourceUrl", renderer)
        self.assertNotIn("n=document.createElement('iframe')", renderer)

        player_start = source.index("function stopAllInlineMediaPlayers(){")
        player_end = source.index("\n\nfunction splitReadableParagraph", player_start)
        player_handler = source[player_start:player_end]
        self.assertIn("document.querySelectorAll('.sifo-inline-media-player')", player_handler)
        self.assertIn("stopAllInlineMediaPlayers()", player_handler)
        self.assertIn("n=document.createElement('iframe')", player_handler)
        self.assertIn("n.referrerPolicy='strict-origin-when-cross-origin'", player_handler)
        self.assertIn("function youtubeFallbackPlayers(videoId)", player_handler)
        self.assertIn("media.src='/api/media/youtube/'", player_handler)
        self.assertIn("media.controls=true", player_handler)
        self.assertIn("media.addEventListener('loadedmetadata'", player_handler)
        self.assertIn("media.addEventListener('error'", player_handler)
        self.assertIn("['Invidious · Nadeko','https://inv.nadeko.net']", source)
        self.assertIn("['Invidious · NerdVPN','https://invidious.nerdvpn.de']", source)
        self.assertIn("local=1&quality=dash&controls=1&region=ID", source)
        self.assertIn("sourceSelect.addEventListener('change'", player_handler)
        self.assertIn("sifo-youtube-frontend-select", source)
        self.assertNotIn("https://piped.video/embed/", source)
        self.assertIn("sifo-media-card-playing", source)
        self.assertNotIn("sendYouTubePlayerCommand", player_handler)
        self.assertNotIn("youtubePlayerUrl.searchParams.set('autoplay','1')", player_handler)
        self.assertNotIn("Watch on YouTube", player_handler)
        self.assertIn("sifo-media-close", player_handler)
        self.assertIn("sifo-media-source-link", player_handler)
        self.assertIn('<meta name="referrer" content="strict-origin-when-cross-origin">', source)


class MediaProviderEmbedResolutionTests(SimpleTestCase):
    def test_youtube_watch_shortlink_shorts_and_live_urls(self):
        cases = (
            ("https://www.youtube.com/watch?v=AbCdEf12345", ("YouTube", "https://www.youtube.com/embed/AbCdEf12345")),
            ("https://youtu.be/AbCdEf12345", ("YouTube", "https://www.youtube.com/embed/AbCdEf12345")),
            ("https://www.youtube.com/shorts/AbCdEf12345", ("YouTube", "https://www.youtube.com/embed/AbCdEf12345")),
            ("https://music.youtube.com/watch?v=AbCdEf12345", ("YouTube", "https://www.youtube.com/embed/AbCdEf12345")),
            ("https://www.youtube.com/live/AbCdEf12345", ("YouTube", "https://www.youtube.com/embed/AbCdEf12345")),
        )
        for url, expected in cases:
            with self.subTest(url=url):
                self.assertEqual(services._safe_video_embed(url), expected)

    def test_odysee_page_and_embed_urls(self):
        expected = ("Odysee", "https://odysee.com/$/embed/@creator:abc/official-video")
        self.assertEqual(services._safe_video_embed("https://odysee.com/@creator:abc/official-video"), expected)
        self.assertEqual(services._safe_video_embed("https://odysee.com/$/embed/@creator:abc/official-video"), expected)

    def test_peertube_uuid_and_short_uuid_keep_their_instance_player(self):
        uuid = "9c9de5e8-0a1e-484a-b099-e80766180a6d"
        short_uuid = "2y84q2MQUMWPbiEcxNXMgC"
        with patch.object(services, "_media_host_is_public", return_value=True):
            self.assertEqual(
                services._safe_video_embed(f"https://tube.example/videos/watch/{uuid}"),
                ("PeerTube", f"https://tube.example/videos/embed/{uuid}"),
            )
            self.assertEqual(
                services._safe_video_embed(f"https://tube.example/w/{short_uuid}"),
                ("PeerTube", f"https://tube.example/videos/embed/{short_uuid}"),
            )
            self.assertEqual(
                services._safe_video_embed(f"https://tube.example:8443/videos/watch/{uuid}"),
                ("PeerTube", f"https://tube.example:8443/videos/embed/{uuid}"),
            )

    def test_peertube_private_or_unresolvable_instance_is_rejected(self):
        uuid = "9c9de5e8-0a1e-484a-b099-e80766180a6d"
        with patch.object(services, "_media_host_is_public", return_value=False):
            self.assertIsNone(services._safe_video_embed(f"https://tube.example/videos/watch/{uuid}"))

    def test_bilibili_video_shortlink_and_bangumi_episode(self):
        bvid = "BV1B7411m7LV"
        self.assertEqual(
            services._safe_video_embed(f"https://www.bilibili.com/video/{bvid}"),
            ("Bilibili", "https://player.bilibili.com/player.html?bvid=" + bvid),
        )
        self.assertEqual(
            services._safe_video_embed(f"https://b23.tv/{bvid}"),
            ("Bilibili", "https://player.bilibili.com/player.html?bvid=" + bvid),
        )
        self.assertEqual(
            services._safe_video_embed(
                "https://player.bilibili.com/player.html?bvid=" + bvid
            ),
            ("Bilibili", "https://player.bilibili.com/player.html?bvid=" + bvid),
        )
        self.assertEqual(
            services._safe_video_embed("https://www.bilibili.com/bangumi/play/ep12345"),
            ("Bilibili", "https://player.bilibili.com/player.html?episodeId=12345"),
        )

    def test_peertube_search_normalizes_host_and_uuid_only_results(self):
        response = Mock()
        response.json.return_value = {
            "data": [{
                "name": "Ayumi Hamasaki Voyage",
                "host": "tube.example",
                "uuid": "9c9de5e8-0a1e-484a-b099-e80766180a6d",
                "thumbnailPath": "/lazy-load-thumbnails/video.jpg",
            }]
        }
        with patch.object(services.requests, "get", return_value=response):
            results = services._peertube_search_candidates("Ayumi Hamasaki", 8)
        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["url"],
            "https://tube.example/videos/watch/9c9de5e8-0a1e-484a-b099-e80766180a6d",
        )
        self.assertEqual(results[0]["thumbnailPath"], "/lazy-load-thumbnails/video.jpg")


class ProviderWideVideoDiscoveryTests(SimpleTestCase):
    def test_video_search_queries_each_major_provider_and_returns_posters(self):
        youtube = {
            "title": "Ayumi Hamasaki Voyage Official Video",
            "href": "https://www.youtube.com/watch?v=AbCdEf12345",
        }
        odysee = {
            "title": "Ayumi Hamasaki Voyage",
            "href": "https://odysee.com/@ayumi:abc/voyage",
            "thumbnail": "https://cdn.odysee.example/voyage.jpg",
        }
        bilibili = {
            "title": "Ayumi Hamasaki Voyage",
            "href": "https://www.bilibili.com/video/BV1B7411m7LV",
            "thumbnail": "https://i0.hdslb.com/bfs/archive/voyage.jpg",
        }
        peertube = {
            "title": "Ayumi Hamasaki Voyage",
            "url": "https://tube.example/videos/watch/9c9de5e8-0a1e-484a-b099-e80766180a6d",
            "thumbnailPath": "/lazy-load-thumbnails/voyage.jpg",
        }

        ddgs = Mock()
        def video_search(search_query, max_results=10):
            return [youtube] if not str(search_query).startswith('"') else []
        def text_search(search_query, max_results=10):
            if "site:odysee.com" in search_query:
                return [odysee]
            if "site:bilibili.com/video" in search_query:
                return [bilibili]
            return []
        ddgs.videos.side_effect = video_search
        ddgs.text.side_effect = text_search

        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_invidious_search_candidates", return_value=[]
        ), patch.object(
            services, "_piped_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[peertube]
        ), patch.object(
            services, "_youtube_embed_is_available", return_value=True
        ), patch.object(services, "_media_host_is_public", return_value=True):
            result = services.tool_video_search("Ayumi Hamasaki Voyage", max_results=8)

        self.assertEqual(result.count("![video:"), 4)
        for platform in ("YouTube", "Odysee", "PeerTube", "Bilibili"):
            self.assertIn("video: " + platform + " | Ayumi Hamasaki Voyage", result)
        self.assertIn("poster=https://i.ytimg.com/vi/AbCdEf12345/hqdefault.jpg", result)
        self.assertIn("poster=https://cdn.odysee.example/voyage.jpg", result)
        self.assertIn("poster=https://i0.hdslb.com/bfs/archive/voyage.jpg", result)
        self.assertIn("poster=https://tube.example/lazy-load-thumbnails/voyage.jpg", result)
        self.assertIn("source=https://www.youtube.com/watch?v=AbCdEf12345", result)
        self.assertIn("source=https://odysee.com/@ayumi:abc/voyage", result)
        self.assertIn("source=https://tube.example/videos/watch/9c9de5e8-0a1e-484a-b099-e80766180a6d", result)
        text_queries = [call.args[0] for call in ddgs.text.call_args_list]
        self.assertTrue(any("site:youtube.com" in query for query in text_queries))
        self.assertTrue(any("site:odysee.com" in query for query in text_queries))
        self.assertTrue(any("site:bilibili.com/video" in query for query in text_queries))

    def test_native_platform_results_are_kept_when_metasearch_is_empty(self):
        ddgs = Mock()
        ddgs.videos.return_value = []
        ddgs.text.return_value = []
        native_results = {
            "_youtube_search_candidates": [{
                "title": "Ayumi Hamasaki YouTube official video",
                "href": "https://www.youtube.com/watch?v=AbCdEf12345",
            }],
            "_odysee_search_candidates": [{
                "title": "Ayumi Hamasaki Odysee concert",
                "href": "https://odysee.com/@ayumi:abcd/artist-live:0123456789abcdef",
            }],
            "_bilibili_search_candidates": [{
                "title": "Ayumi Hamasaki Bilibili concert",
                "href": "https://www.bilibili.com/video/BV1xx411c7mD",
            }],
        }

        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_invidious_search_candidates", return_value=[]
        ), patch.object(
            services, "_piped_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_search_candidates",
            return_value=native_results["_youtube_search_candidates"]
        ), patch.object(
            services, "_odysee_search_candidates",
            return_value=native_results["_odysee_search_candidates"]
        ), patch.object(
            services, "_bilibili_search_candidates",
            return_value=native_results["_bilibili_search_candidates"]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_embed_is_available", return_value=True
        ):
            result = services.tool_video_search("Ayumi Hamasaki", max_results=8)

        self.assertEqual(result.count("![video:"), 3)
        self.assertIn("video: YouTube | Ayumi Hamasaki YouTube official video", result)
        self.assertIn("video: Odysee | Ayumi Hamasaki Odysee concert", result)
        self.assertIn("video: Bilibili | Ayumi Hamasaki Bilibili concert", result)
        self.assertLess(result.index("video: YouTube"), result.index("video: Odysee"))
        self.assertLess(result.index("video: Odysee"), result.index("video: Bilibili"))


    def test_youtube_oembed_preflight_rejects_unembeddable_videos(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"title": "Embeddable video", "html": "<iframe></iframe>"}
        with patch.object(services.requests, "get", return_value=response) as request:
            self.assertTrue(
                services._youtube_embed_is_available(
                    "https://www.youtube.com/watch?v=AbCdEf12345"
                )
            )
        self.assertEqual(request.call_args.args[0], "https://www.youtube.com/oembed")
        self.assertEqual(request.call_args.kwargs["params"]["format"], "json")

        response.status_code = 401
        with patch.object(services.requests, "get", return_value=response):
            self.assertFalse(
                services._youtube_embed_is_available(
                    "https://www.youtube.com/watch?v=AbCdEf12345"
                )
            )

    def test_youtube_results_are_exhausted_before_other_platform_fallbacks(self):
        ddgs = Mock()
        ddgs.videos.return_value = []
        ddgs.text.return_value = []
        youtube = [
            {
                "title": "Ayumi Hamasaki official music video",
                "href": "https://www.youtube.com/watch?v=AbCdEf12345",
            },
            {
                "title": "Ayumi Hamasaki live concert",
                "href": "https://www.youtube.com/watch?v=ZyXwVu98765",
            },
            {
                "title": "Ayumi Hamasaki restricted video",
                "href": "https://www.youtube.com/watch?v=Blocked12345",
            },
        ]
        odysee = [{
            "title": "Ayumi Hamasaki Odysee live",
            "href": "https://odysee.com/@ayumi:abcd/artist-live:0123456789abcdef",
        }]
        peer = [{
            "title": "Ayumi Hamasaki PeerTube live",
            "url": "https://tube.example/videos/watch/9c9de5e8-0a1e-484a-b099-e80766180a6d",
        }]

        def embed_status(watch_url):
            return "Blocked12345" not in watch_url

        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_invidious_search_candidates", return_value=[]
        ), patch.object(
            services, "_piped_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_search_candidates", return_value=youtube
        ), patch.object(
            services, "_youtube_embed_is_available", side_effect=embed_status
        ), patch.object(
            services, "_odysee_search_candidates", return_value=odysee
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=peer
        ), patch.object(services, "_media_host_is_public", return_value=True):
            rendered = services.tool_video_search("Ayumi Hamasaki", max_results=6)

        self.assertEqual(rendered.count("![video:"), 5)
        first_youtube = rendered.index("video: YouTube")
        second_youtube = rendered.index("video: YouTube", first_youtube + 1)
        third_youtube = rendered.index("video: YouTube", second_youtube + 1)
        first_odysee = rendered.index("video: Odysee")
        first_peer = rendered.index("video: PeerTube")
        self.assertLess(first_youtube, second_youtube)
        self.assertLess(second_youtube, third_youtube)
        self.assertLess(third_youtube, first_odysee)
        self.assertLess(first_odysee, first_peer)
        # A blocked/rate-limited oEmbed check must not erase a real YouTube result.
        self.assertIn("Blocked12345", rendered)
        self.assertIn("source=https://www.youtube.com/watch?v=AbCdEf12345", rendered)
        self.assertIn("source=https://www.youtube.com/watch?v=ZyXwVu98765", rendered)


    def test_video_search_returns_at_least_twenty_unique_results_when_available(self):
        ddgs = Mock()
        ddgs.videos.return_value = [
            {
                "title": f"Ayumi Hamasaki concert video {index}",
                "href": f"https://www.youtube.com/watch?v=Video{index:07d}",
                "description": "Ayumi Hamasaki concert",
            }
            for index in range(20)
        ]
        ddgs.text.return_value = []
        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_invidious_search_candidates", return_value=[]
        ), patch.object(
            services, "_piped_search_candidates", return_value=[]
        ), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[]
        ):
            rendered = services.tool_video_search("Ayumi Hamasaki", max_results=12)
        self.assertEqual(rendered.count("![video:"), 20)
        self.assertEqual(len(set(re.findall(r"youtube.com/embed/([A-Za-z0-9_-]+)", rendered))), 20)

    def test_video_search_next_page_returns_a_different_ranked_slice(self):
        ddgs = Mock()
        records = [
            {
                "title": f"Ayumi Hamasaki concert video {index}",
                "href": f"https://www.youtube.com/watch?v=Video{index:07d}",
                "description": "Ayumi Hamasaki concert",
            }
            for index in range(40)
        ]
        ddgs.videos.return_value = records
        ddgs.text.return_value = []
        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[]
        ):
            first = services.tool_video_search("Ayumi Hamasaki", max_results=20, page=1)
            second = services.tool_video_search("Ayumi Hamasaki", max_results=20, page=2)
        first_ids = set(re.findall(r"youtube.com/embed/([A-Za-z0-9_-]+)", first))
        second_ids = set(re.findall(r"youtube.com/embed/([A-Za-z0-9_-]+)", second))
        self.assertEqual(len(first_ids), 20)
        self.assertEqual(len(second_ids), 20)
        self.assertTrue(first_ids.isdisjoint(second_ids))

    def test_video_cards_show_thumbnails_and_platform_fallback_links(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("posterField=meta.find(part=>part.startsWith('poster='))", source)
        self.assertIn("n.dataset.mediaSource=sourceUrl", source)
        self.assertIn("sifo-media-poster", source)
        self.assertIn("sifo-media-source-link", source)
        self.assertIn("function youtubeFallbackPlayers(videoId)", source)
        self.assertIn("media.src='/api/media/youtube/'", source)
        self.assertIn("media.controls=true", source)
        self.assertIn("['Invidious · Nadeko','https://inv.nadeko.net']", source)
        self.assertIn("['Invidious · NerdVPN','https://invidious.nerdvpn.de']", source)
        self.assertIn("sourceSelect.addEventListener('change'", source)
        self.assertNotIn("https://piped.video/embed/", source)
        self.assertNotIn("data-sifo-youtube-command", source)
        self.assertNotIn("enablejsapi", source)
        self.assertIn("sifo-video-next-page", source)
        self.assertIn("mediaPage:page+1", source)
        self.assertIn("media_page", source)
        self.assertIn("Buka di ", source)
        self.assertIn("Open original on ", source)
        self.assertIn("segments.length!==1||/^[A-Za-z0-9_@.-]{1,150}:[0-9a-f]{16,64}$/i.test(segments[0])", source)
        self.assertIn(".sifo-video-embed{display:block", source)
        self.assertIn(".sifo-audio-embed{display:block", source)
        self.assertIn("min-height:0;aspect-ratio:16/9;border:0;border-radius:12px;background:#000", source)


class YouTubeNativeStreamEndpointTests(SimpleTestCase):
    def setUp(self):
        views._YOUTUBE_STREAM_CACHE.clear()

    def tearDown(self):
        views._YOUTUBE_STREAM_CACHE.clear()

    def _request(self, path, **headers):
        request = RequestFactory().get(path, **headers)
        request.user = SimpleNamespace(is_authenticated=True)
        return request

    def test_youtube_format_extraction_selects_progressive_stream_without_downloading(self):
        import sys

        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured["options"] = options

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def extract_info(self, url, download=False):
                captured["url"] = url
                captured["download"] = download
                return {
                    "url": "https://rr1---sn-test.googlevideo.com/videoplayback?expire=4102444800",
                    "ext": "mp4",
                    "vcodec": "avc1.64001f",
                    "acodec": "mp4a.40.2",
                    "http_headers": {"User-Agent": "SIFO yt-dlp test"},
                }

        with patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}):
            stream = views._get_youtube_stream_format("AbCdEf12345", "video")

        self.assertEqual(
            captured["url"],
            "https://www.youtube.com/watch?v=AbCdEf12345",
        )
        self.assertFalse(captured["download"])
        self.assertTrue(captured["options"]["skip_download"])
        self.assertIn("best[ext=mp4]", captured["options"]["format"])
        self.assertEqual(stream["mime_type"], "video/mp4")
        self.assertEqual(stream["headers"]["User-Agent"], "SIFO yt-dlp test")
        self.assertEqual(stream["headers"]["Accept-Encoding"], "identity")

    def test_native_stream_proxy_forwards_byte_range_and_returns_partial_content(self):
        stream = {
            "url": "https://rr1---sn-test.googlevideo.com/videoplayback",
            "headers": {"User-Agent": "SIFO test"},
            "mime_type": "video/mp4",
        }
        upstream = Mock()
        upstream.status_code = 206
        upstream.headers = {
            "Content-Type": "video/mp4",
            "Content-Length": "4",
            "Content-Range": "bytes 0-3/100",
            "Accept-Ranges": "bytes",
        }
        upstream.iter_content.return_value = [b"test"]

        request = self._request(
            "/api/media/youtube/AbCdEf12345/stream/",
            HTTP_RANGE="bytes=0-3",
        )
        with patch.object(views, "_get_youtube_stream_format", return_value=stream), patch.object(
            views.requests, "get", return_value=upstream
        ) as upstream_get:
            response = views.api_youtube_media_stream(request, "AbCdEf12345")
            body = b"".join(response.streaming_content)

        self.assertEqual(response.status_code, 206)
        self.assertEqual(response["Content-Range"], "bytes 0-3/100")
        self.assertEqual(response["Accept-Ranges"], "bytes")
        self.assertEqual(body, b"test")
        self.assertEqual(upstream_get.call_args.kwargs["headers"]["Range"], "bytes=0-3")
        self.assertTrue(upstream_get.call_args.kwargs["stream"])
        upstream.close.assert_called_once()

    def test_expired_googlevideo_url_is_refreshed_once_after_http_403(self):
        old_stream = {
            "url": "https://rr1---sn-test.googlevideo.com/expired",
            "headers": {},
            "mime_type": "video/mp4",
        }
        fresh_stream = {
            "url": "https://rr2---sn-test.googlevideo.com/refreshed",
            "headers": {},
            "mime_type": "video/mp4",
        }
        forbidden = Mock(status_code=403, headers={})
        forbidden.close = Mock()
        playable = Mock(status_code=200)
        playable.headers = {"Content-Type": "video/mp4"}
        playable.iter_content.return_value = [b"stream"]
        with patch.object(
            views, "_get_youtube_stream_format", side_effect=[old_stream, fresh_stream]
        ) as extract, patch.object(
            views.requests, "get", side_effect=[forbidden, playable]
        ) as upstream_get:
            response = views.api_youtube_media_stream(
                self._request("/api/media/youtube/AbCdEf12345/stream/"),
                "AbCdEf12345",
            )
            body = b"".join(response.streaming_content)

        self.assertEqual(body, b"stream")
        self.assertEqual(extract.call_count, 2)
        self.assertEqual(upstream_get.call_count, 2)
        self.assertIn("refreshed", upstream_get.call_args.args[0])

    def test_invalid_video_id_is_rejected_before_extraction(self):
        with patch.object(views, "_get_youtube_stream_format") as extract:
            response = views.api_youtube_media_stream(
                self._request("/api/media/youtube/not-an-id/stream/"),
                "not-an-id",
            )
        self.assertEqual(response.status_code, 400)
        extract.assert_not_called()

    def test_only_googlevideo_https_hosts_are_accepted_for_streams(self):
        self.assertTrue(
            views._youtube_googlevideo_url(
                "https://rr1---sn-test.googlevideo.com/videoplayback"
            )
        )
        self.assertFalse(
            views._youtube_googlevideo_url("https://evil.example/videoplayback")
        )
        self.assertFalse(
            views._youtube_googlevideo_url("http://rr1---sn-test.googlevideo.com/videoplayback")
        )


class DirectMediaDownloadEndpointTests(SimpleTestCase):
    def test_photo_endpoint_sends_attachment_for_individual_download(self):
        asset_id = "12345678-1234-5678-1234-567812345678"
        with tempfile.TemporaryDirectory() as temp_dir:
            photo = Path(temp_dir) / "photo-01.jpg"
            photo.write_bytes(b"\\xff\\xd8\\xffphoto")
            request = RequestFactory().get(
                f"/api/media-search/{asset_id}/images/photo-01.jpg/?download=1",
                HTTP_HOST="127.0.0.1",
                REMOTE_ADDR="127.0.0.1",
            )
            with patch.object(
                views, "resolve_media_search_image", return_value=(photo, "image/jpeg")
            ):
                response = views.api_media_search_image(
                    request, asset_id, "photo-01.jpg"
                )

            self.assertEqual(response.status_code, 200)
            self.assertIn("attachment", response["Content-Disposition"])
            self.assertIn("photo-01.jpg", response["Content-Disposition"])
            response.close()

    def test_zip_archive_endpoint_uses_zip_mime_and_attachment_name(self):
        asset_id = "12345678-1234-5678-1234-567812345678"
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = Path(temp_dir) / "photos.zip"
            archive.write_bytes(b"PK\\x03\\x04test")
            request = RequestFactory().get(
                f"/api/media-search/{asset_id}/archive/",
                HTTP_HOST="127.0.0.1",
                REMOTE_ADDR="127.0.0.1",
            )
            with patch.object(views, "resolve_media_search_archive", return_value=archive):
                response = views.api_media_search_archive(request, asset_id)

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/zip")
            self.assertIn("attachment", response["Content-Disposition"])
            self.assertIn(".zip", response["Content-Disposition"])
            response.close()


class AssistantResponseRenderingContractTests(SimpleTestCase):
    def test_web_reader_preserves_original_layout_styles_images_and_captions(self):
        factory = RequestFactory()
        request = factory.get(
            "/api/web-reader/",
            {"url": "https://example.org/gta-guide"},
            HTTP_HOST="127.0.0.1",
            REMOTE_ADDR="127.0.0.1",
        )
        source_html = """<!doctype html>
        <html><head>
          <title>GTA 5 Guide</title>
          <link rel="stylesheet" href="/assets/article.css">
          <script>window.mustNotRun = true;</script>
        </head><body>
          <header class="source-site-header">Original source header</header>
          <main class="source-article">
            <h1>GTA 5 Guide</h1>
            <figure class="hero-image">
              <img src="/images/placeholder.gif"
                   data-src="/images/gta-cover.jpg"
                   data-srcset="/images/gta-small.jpg 480w, /images/gta-cover.jpg 1200w"
                   alt="GTA 5 cover" onerror="alert(1)">
              <figcaption>GTA 5 guide cover image</figcaption>
            </figure>
            <table class="source-table"><tr><td>Original table</td></tr></table>
          </main>
        </body></html>"""
        response = Mock()
        response.status_code = 200
        response.headers = {"Content-Type": "text/html; charset=utf-8"}
        response.encoding = "utf-8"
        response.iter_content.return_value = [source_html.encode("utf-8")]
        response.raise_for_status.return_value = None
        response.close = Mock()

        with patch.object(views.socket, "getaddrinfo", return_value=[
            (None, None, None, None, ("93.184.216.34", 0))
        ]), patch.object(views.requests, "get", return_value=response):
            result = views.api_web_reader(request)

        self.assertEqual(result.status_code, 200)
        payload = json.loads(result.content.decode("utf-8"))
        page_html = payload["html"]
        self.assertIn("Original source header", page_html)
        self.assertIn('class="source-article"', page_html)
        self.assertIn('href="https://example.org/assets/article.css"', page_html)
        self.assertIn('src="https://example.org/images/gta-cover.jpg"', page_html)
        self.assertIn(
            'srcset="/images/gta-small.jpg 480w, /images/gta-cover.jpg 1200w"',
            page_html,
        )
        self.assertIn("GTA 5 guide cover image", page_html)
        self.assertIn('alt="GTA 5 cover"', page_html)
        self.assertIn('class="source-table"', page_html)
        self.assertNotIn("mustNotRun", page_html)
        self.assertNotIn("onerror", page_html)
        self.assertIn("https://example.org/gta-guide", page_html)
        self.assertEqual(payload["reader"], "Sanitized original HTML")
        response.close.assert_called_once()

    def test_web_research_uses_one_inline_article_flow_with_embedded_images(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertNotIn("function appendSourcePageReader(", source)
        self.assertNotIn("SIFO_WEB_PAGE_URL", source)
        self.assertIn("video=alt.match(/^video:\\s*(.*)$/i)", source)
        self.assertIn("audio=alt.match(/^audio:\\s*(.*)$/i)", source)
        self.assertIn("mediaLabel=video||audio", source)
        self.assertIn("if(mediaLabel){", source)
        self.assertIn("const h=safeVideoEmbedUrl(image[2])", source)
        self.assertIn("n=document.createElement('iframe')", source)
        self.assertIn("n=document.createElement('img')", source)
        self.assertNotIn("n.referrerPolicy='no-referrer'", source)
        self.assertIn("else c.textContent=String(text??'')", source)


    def test_cached_original_source_is_served_byte_for_byte_for_inline_chat_rendering(self):
        factory = RequestFactory()
        original_html = (
            b"<!doctype html><html><head><title>Wikipedia</title></head>"
            b"<body><main><h1>Original Wikipedia page</h1>"
            b"<p>Exact spacing  and punctuation remain in the archived bytes.</p>"
            b"</main></body></html>"
        )
        source = {
            "html_bytes": original_html,
            "content_type": "text/html; charset=utf-8",
            "url": "https://en.wikipedia.org/wiki/Example",
            "title": "Wikipedia",
        }
        request = factory.get(
            "/api/web-reader/",
            {"source_id": "S" * 32},
            HTTP_HOST="127.0.0.1",
            REMOTE_ADDR="127.0.0.1",
        )
        with patch.object(views, "_chat_owner_id", return_value=71), patch.object(
            views, "get_cached_web_research_source", return_value=source
        ) as cached:
            response = views.api_web_reader(request)

        self.assertEqual(response.status_code, 200)
        cached.assert_called_once_with("S" * 32, 71)
        self.assertIn(b"<h1>Original Wikipedia page</h1>", response.content)
        self.assertIn(b"Exact spacing  and punctuation remain", response.content)
        self.assertEqual(response.content, original_html, "Inline rendering must not mutate the archived source bytes.")
        self.assertIn("sandbox", response["Content-Security-Policy"])
        self.assertIn("script-src 'none'", response["Content-Security-Policy"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_cached_utf16_source_is_returned_without_byte_rewriting(self):
        factory = RequestFactory()
        original_html = (
            '<!doctype html><html><head><title>UTF-16 source</title></head>'
            '<body><p>Leave the original encoding untouched.</p></body></html>'
        ).encode("utf-16")
        source = {
            "html_bytes": original_html,
            "content_type": "text/html; charset=utf-16",
            "url": "https://example.org/utf16",
            "title": "UTF-16 source",
        }
        request = factory.get(
            "/api/web-reader/",
            {"source_id": "U" * 32},
            HTTP_HOST="127.0.0.1",
            REMOTE_ADDR="127.0.0.1",
        )
        with patch.object(views, "_chat_owner_id", return_value=71), patch.object(
            views, "get_cached_web_research_source", return_value=source
        ):
            response = views.api_web_reader(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, original_html)

    def test_chat_renderer_flattens_original_source_into_the_existing_ai_bubble(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("SIFO_WEB_SOURCE_PAGE", source)
        self.assertIn("source_id=", source)
        self.assertIn("loadOriginalSourceInline", source)
        self.assertIn("new DOMParser().parseFromString", source)
        self.assertIn("function renderOriginalSourceMarkup(anchor,markup,sourceUrl)", source)
        self.assertIn("anchor.replaceWith(fragment)", source)
        self.assertIn("container.append(sourceLabel,sourceAnchor)", source)
        self.assertIn("if(role==='ai')renderMarkdownArticle(c,text);", source)
        self.assertIn("bubble.append(c);", source)
        self.assertIn("clone.setAttribute('data-sifo-source-content','true')", source)
        self.assertIn("sanitizeOriginalSourceInlineStyle(value,baseUrl)", source)
        self.assertIn("sanitizeOriginalSourceInlineStyle(raw,baseUrl)", source)
        self.assertIn("embedded.className='sifo-embedded-resource-link'", source)
        self.assertIn("clone.setAttribute('data-sifo-source-content','true')", source)
        self.assertIn("'autofocus','crossorigin','bgcolor','color','text','link','vlink','alink','bordercolor','background'", source)
        self.assertIn("clone.setAttribute('decoding','async')", source)
        self.assertIn("clone.style.maxWidth='100%'", source)
        self.assertIn("sourceTables.forEach(table=>", source)
        self.assertIn("className='sifo-source-table-wrap'", source)
        self.assertIn("table.parentElement?.closest('table')", source)
        self.assertIn("'background-image','background-size',", source)
        self.assertIn("'background-repeat','background-position'", source)
        self.assertIn("#page-chat .article-body [data-sifo-source-content]", source)
        self.assertIn("#page-chat .article-body [data-sifo-source-content] .thumb.tright", source)
        self.assertIn("#page-chat .article-body [data-sifo-source-content] .infobox", source)
        self.assertIn("#page-chat .article-body [data-sifo-source-content] .portable-infobox", source)
        self.assertIn("#page-chat .article-body [data-sifo-source-content] .wds-gallery", source)
        self.assertIn("#page-chat .article-body [data-sifo-source-content] .gallerybox", source)
        self.assertIn("#page-chat .sifo-source-table-wrap>table", source)
        self.assertIn("safeOriginalResourceUrl(doubleQuoted??singleQuoted??unquoted??'',baseUrl,'image')", source)
        self.assertIn("raw=raw.replace(/url", source)
        self.assertNotIn("'autofocus','class','bgcolor'", source)
        self.assertIn("color:var(--text)!important", source)
        self.assertIn("background-color:transparent!important", source)
        self.assertIn("clone.setAttribute('loading','lazy')", source)
        self.assertNotIn(" 'class','bgcolor'", source)
        self.assertNotIn("attachShadow(", source)
        self.assertNotIn("sifo-source-inline-host", source)
        self.assertNotIn("sifo-source-document", source)
        self.assertNotIn("sifo-source-body", source)
        self.assertNotIn("sifo-source-card", source)
        self.assertNotIn("sifo-sources-stack", source)
        self.assertNotIn("frame.src='/api/web-reader/", source)
        self.assertIn("function safeVideoEmbedUrl(raw)", source)
        self.assertIn("youtubeHosts.has(host)", source)
        self.assertIn("if(host==='player.bilibili.com'&&path==='/player.html')", source)
        self.assertIn("n.referrerPolicy='strict-origin-when-cross-origin'", source)
        self.assertNotIn("frame.contentDocument", source)


    def test_source_images_keep_inline_flow_and_have_safe_lazy_fallbacks(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("[data-sifo-source-content] img{display:inline-block;", source)
        self.assertIn("[data-sifo-source-content] figure>img", source)
        self.assertIn("[data-sifo-source-content] figcaption{display:block;", source)
        self.assertIn("clone.setAttribute('loading','lazy')", source)
        self.assertIn("clone.setAttribute('fetchpriority','auto')", source)
        self.assertIn("'data-hi-res-src','data-image-url','data-url'", source)
        self.assertIn("'data-hi-res-srcset','data-image-srcset'", source)
        self.assertIn("clone.addEventListener('error',()=>", source)
        self.assertIn("[lazySource,currentSource,fallbackSource]", source)
        self.assertIn("clone.dataset.sifoFallbackTried='true'", source)
        self.assertIn("['srcdoc','nonce','integrity','autofocus','crossorigin'", source)

    def test_source_tables_keep_readable_cells_and_horizontal_overflow(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("className='sifo-source-table-wrap'", source)
        self.assertIn("table.parentElement?.closest('table')", source)
        self.assertIn("width:max-content;min-width:100%;max-width:none;table-layout:auto", source)
        self.assertIn("white-space:normal;overflow-wrap:anywhere;word-break:normal", source)
        self.assertIn("sifo-source-table-wrap>table caption", source)
        self.assertIn(".infobox,.vertical-navbox,.navbox,.metadata,[role=", source)
        self.assertIn(".thumb.tright", source)
        self.assertIn(".portable-infobox", source)


    def test_long_flattened_ai_paragraphs_are_split_into_readable_blocks(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("function splitReadableParagraph(value)", source)
        self.assertIn("if(text.length<=420||sentences.length<3)return [text]", source)
        self.assertIn("splitReadableParagraph(para.join(' ')).forEach(chunk=>", source)

class ProviderConfigurationTests(SimpleTestCase):
    def test_rejects_unknown_provider(self):
        with self.assertRaises(ValueError):
            providers.simpan_konfig("not-a-provider", "model")

    def test_rejects_empty_model(self):
        with self.assertRaises(ValueError):
            providers.simpan_konfig("ollama", "")

    @patch.object(providers, "ollama_models", return_value=[])
    def test_ollama_must_be_online_and_have_models(self, _models):
        with self.assertRaises(RuntimeError):
            providers.simpan_konfig("ollama", "qwen2.5:3b")

    @patch.dict("os.environ", {}, clear=True)
    def test_cloud_provider_requires_api_key(self):
        with self.assertRaises(RuntimeError):
            providers.simpan_konfig("openai", "gpt-4o-mini")

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test-only"})
    def test_cloud_provider_rejects_unknown_model(self):
        with self.assertRaises(ValueError):
            providers.simpan_konfig("openai", "made-up-model")


    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch.object(providers, "_baca_konfig", return_value={
        "provider": "litellm", "model": "fm3-nothink:latest",
    })
    def test_vulkan_mode_does_not_force_remote_provider_into_ollama(self, _config):
        self.assertEqual(providers.konfig_aktif(), ("litellm", "fm3-nothink:latest"))

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch.object(providers, "_baca_konfig", return_value={
        "provider": "ollama", "model": "qwen3:latest",
    })
    def test_vulkan_mode_keeps_any_selected_ollama_model(self, _config):
        self.assertEqual(providers.konfig_aktif(), ("ollama", "qwen3:latest"))

    def test_source_only_results_do_not_require_model_vram(self):
        for marker in ("source_fallback", "source_display_only"):
            with self.subTest(marker=marker):
                with patch("brain_app.views.force_ollama_vulkan", return_value=True):
                    with patch("brain_app.views.provider_uses_local_ollama") as local_provider:
                        result = views._require_full_vulkan_gpu({
                            marker: True,
                            "gpu": None,
                        })
                self.assertIsNone(result)
                local_provider.assert_not_called()

    def test_non_inference_result_does_not_require_gpu_metrics(self):
        with patch("brain_app.views.force_ollama_vulkan", return_value=True):
            with patch("brain_app.views.provider_uses_local_ollama") as local_provider:
                with patch("brain_app.views.ollama_manager.gpu_acceleration_active") as gpu_check:
                    result = views._require_full_vulkan_gpu({
                        "language_switch": True,
                        "gpu": None,
                    })
        self.assertIsNone(result)
        local_provider.assert_not_called()
        gpu_check.assert_not_called()

    def test_local_inference_still_requires_positive_gpu_verification(self):
        with patch("brain_app.views.force_ollama_vulkan", return_value=True):
            with patch("brain_app.views.provider_uses_local_ollama", return_value=True):
                with patch("brain_app.views.konfig_aktif", return_value=("ollama", "test-model")):
                    with patch("brain_app.views.ollama_manager.gpu_acceleration_active", return_value=False):
                        result = views._require_full_vulkan_gpu({
                            "_gpu_verification_required": True,
                            "gpu": {"gpu_percent": 0, "gpu_active": False},
                        })
        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 503)
        self.assertIn("Chat diblokir", result.content.decode("utf-8"))

    def test_verified_partial_gpu_offload_is_accepted_by_view_guard(self):
        with patch("brain_app.views.force_ollama_vulkan", return_value=True):
            with patch("brain_app.views.provider_uses_local_ollama", return_value=True):
                with patch("brain_app.views.konfig_aktif", return_value=("ollama", "test-model")):
                    result = views._require_full_vulkan_gpu({
                        "_gpu_verification_required": True,
                        "gpu": {
                            "gpu_percent": 53,
                            "gpu_active": True,
                            "partial_gpu": True,
                        },
                    })
        self.assertIsNone(result)

    @patch("brain_app.providers.requests.post")
    def test_stop_closing_active_response_raises_clean_cancellation(self, post):
        response = post.return_value
        response.raise_for_status.return_value = None
        def interrupted_json():
            providers.cancel_ollama_request(7, "interrupt-me")
            raise providers.requests.exceptions.ConnectionError("socket closed")
        response.json.side_effect = interrupted_json
        with providers.ollama_request_scope(7, "interrupt-me"):
            with self.assertRaises(providers.OllamaRequestCancelled):
                providers._chat_ollama("fm3-nothink:latest", [{"role": "user", "content": "go"}], [])
        response.close.assert_called()

    def test_emergency_stop_marks_the_active_ollama_request(self):
        with providers.ollama_request_scope(42, "stop-request"):
            self.assertTrue(providers.cancel_ollama_request(42, "stop-request"))
            with self.assertRaises(providers.OllamaRequestCancelled):
                providers.check_ollama_cancelled()

    def test_chat_llm_rejects_empty_ollama_answer_without_tool_calls(self):
        with patch.object(providers, "_chat_ollama", return_value={
            "content": "  ", "tool_calls": [],
        }):
            with self.assertRaises(providers.EmptyAssistantResponseError):
                providers.chat_llm(
                    [{"role": "user", "content": "hello"}],
                    tools=[],
                    otak=("ollama", "lfm3:latest"),
                )

    def test_chat_llm_allows_tool_call_without_assistant_text(self):
        tool_call = {"id": "call_1", "name": "search", "arguments": {}}
        with patch.object(providers, "_chat_ollama", return_value={
            "content": "", "tool_calls": [tool_call],
        }):
            result = providers.chat_llm(
                [{"role": "user", "content": "search"}],
                tools=[{"type": "function"}],
                otak=("ollama", "lfm3:latest"),
            )
        self.assertEqual(result["tool_calls"], [tool_call])

    def test_litellm_retries_only_live_catalogued_aliases_after_model_failure(self):
        failed = providers.requests.Response()
        failed.status_code = 404
        failed._content = b'{"error":"model not found"}'
        success = providers.requests.Response()
        success.status_code = 200
        success._content = b'{"choices":[{"message":{"content":"fallback answer"}}]}'
        catalogue = providers.requests.Response()
        catalogue.status_code = 200
        catalogue._content = b'{"data":[{"id":"lfm3-agent"},{"id":"granite-agent"}]}'
        with patch.dict(providers.PROVIDERS["litellm"], {"base_url": "http://127.0.0.1:4000/v1"}), \
             patch.object(providers, "_api_key", return_value="test-key"), \
             patch("brain_app.providers.requests.get", return_value=catalogue), \
             patch("brain_app.providers.requests.post", side_effect=[
                 providers.requests.HTTPError("model not found", response=failed), success,
             ]) as post:
            result = providers._chat_openai("litellm", "lfm3-nothink", [{"role": "user", "content": "hello"}], [])
        self.assertEqual(result["content"], "fallback answer")
        self.assertEqual(post.call_args_list[0].kwargs["json"]["model"], "lfm3-nothink")
        self.assertEqual(post.call_args_list[1].kwargs["json"]["model"], "lfm3-agent")

    def test_litellm_falls_back_when_http_200_has_empty_choices(self):
        malformed = Mock()
        malformed.raise_for_status.return_value = None
        malformed.json.return_value = {"choices": []}
        success = Mock()
        success.raise_for_status.return_value = None
        success.json.return_value = {
            "choices": [{"message": {"content": "recovered answer"}}]
        }
        catalogue = Mock()
        catalogue.raise_for_status.return_value = None
        catalogue.json.return_value = {"data": [{"id": "lfm3-agent"}]}
        with patch.dict(providers.PROVIDERS["litellm"], {"base_url": "http://127.0.0.1:4000/v1"}), \
             patch.object(providers, "_api_key", return_value="test-key"), \
             patch("brain_app.providers.requests.get", return_value=catalogue), \
             patch("brain_app.providers.requests.post", side_effect=[malformed, success]) as post:
            result = providers._chat_openai(
                "litellm", "lfm3-nothink",
                [{"role": "user", "content": "hello"}], [],
            )
        self.assertEqual(result["content"], "recovered answer")
        self.assertEqual(post.call_args_list[1].kwargs["json"]["model"], "lfm3-agent")

    def test_litellm_does_not_retry_non_model_bad_request(self):
        invalid = providers.requests.Response()
        invalid.status_code = 400
        invalid._content = b'{"error":{"message":"invalid messages payload"}}'
        with patch.dict(providers.PROVIDERS["litellm"], {"base_url": "http://127.0.0.1:4000/v1"}), \
             patch.object(providers, "_api_key", return_value="test-key"), \
             patch("brain_app.providers.requests.get") as get, \
             patch("brain_app.providers.requests.post", side_effect=providers.requests.HTTPError("bad request", response=invalid)):
            with self.assertRaises(providers.requests.HTTPError):
                providers._chat_openai(
                    "litellm", "lfm3-nothink",
                    [{"role": "user", "content": "hello"}], [],
                )
        get.assert_not_called()

    def test_ollama_single_liquid_model_alias_mapping_is_unchanged(self):
        self.assertEqual(
            providers.ollama_model_target("litellm", "lfm3-agent"),
            "lfm3:latest",
        )
        self.assertEqual(
            providers.ollama_model_target("litellm", "lfm3-nothink"),
            "lfm3-nothink:latest",
        )

    def test_litellm_offline_recovery_loads_cold_installed_model_before_gpu_check(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"models": [{"name": "lfm3:latest"}]}
        events = []

        def generate(*args, **kwargs):
            events.append("generate")
            return {"content": "local answer", "tool_calls": []}

        def verify_gpu(model):
            events.append("gpu_check")
            self.assertEqual(model, "lfm3:latest")
            return {"full_gpu": True, "selected": {"name": model, "gpu_percent": 100}}

        with patch("brain_app.services.requests.get", return_value=response), \
             patch.object(services, "force_ollama_vulkan", return_value=True), \
             patch.object(services, "chat_llm", side_effect=generate) as chat, \
             patch.object(services.ollama_manager, "vulkan_status", side_effect=verify_gpu):
            result = services._try_offline_local_chat(
                [{"role": "user", "content": "hello"}],
                "litellm",
                "lfm3-nothink",
            )
        self.assertEqual(result["answer"], "local answer")
        self.assertEqual(chat.call_args.kwargs["otak"], ("ollama", "lfm3:latest"))
        self.assertEqual(events, ["generate", "gpu_check"])

    def test_litellm_offline_recovery_rejects_cpu_only_result(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"models": [{"name": "lfm3:latest"}]}
        with patch("brain_app.services.requests.get", return_value=response), \
             patch.object(services, "force_ollama_vulkan", return_value=True), \
             patch.object(services, "chat_llm", return_value={
                 "content": "must not be returned", "tool_calls": [],
             }) as chat, \
             patch.object(services.ollama_manager, "vulkan_status", return_value={
                 "gpu_active": False, "full_gpu": False,
                 "selected": {"name": "lfm3:latest", "gpu_percent": 0},
             }) as gpu:
            result = services._try_offline_local_chat(
                [{"role": "user", "content": "hello"}],
                "litellm",
                "lfm3-nothink",
            )
        self.assertIsNone(result)
        chat.assert_called_once()
        gpu.assert_called_once_with("lfm3:latest")

    def test_litellm_offline_recovery_accepts_partial_gpu_offload(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"models": [{"name": "lfm3:latest"}]}
        with patch("brain_app.services.requests.get", return_value=response), \
             patch.object(services, "force_ollama_vulkan", return_value=True), \
             patch.object(services, "chat_llm", return_value={
                 "content": "GPU accelerated answer", "tool_calls": [],
             }) as chat, \
             patch.object(services.ollama_manager, "vulkan_status", return_value={
                 "gpu_active": True, "full_gpu": False, "partial_gpu": True,
                 "selected": {"name": "lfm3:latest", "gpu_percent": 70, "gpu_active": True},
             }) as gpu:
            result = services._try_offline_local_chat(
                [{"role": "user", "content": "hello"}],
                "litellm",
                "lfm3-nothink",
            )
        self.assertIsNotNone(result)
        self.assertEqual(result["answer"], "GPU accelerated answer")
        self.assertEqual(result["model"], "lfm3:latest")
        chat.assert_called_once()
        gpu.assert_called_once_with("lfm3:latest")

    def test_litellm_does_not_hide_authentication_or_quota_failures(self):
        denied = providers.requests.Response()
        denied.status_code = 401
        denied._content = b'{"error":"unauthorized"}'
        with patch.dict(providers.PROVIDERS["litellm"], {"base_url": "http://127.0.0.1:4000/v1"}), \
             patch.object(providers, "_api_key", return_value="test-key"), \
             patch("brain_app.providers.requests.get") as get, \
             patch("brain_app.providers.requests.post", side_effect=providers.requests.HTTPError("unauthorized", response=denied)):
            with self.assertRaises(providers.requests.HTTPError):
                providers._chat_openai("litellm", "lfm3-nothink", [{"role": "user", "content": "hello"}], [])
        get.assert_not_called()

    def test_strict_ollama_generate_uses_vulkan_gpu_layers(self):
        with patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"}):
            with patch.object(providers, "konfig_aktif", return_value=("ollama", "fm3-nothink:latest")):
                with patch("brain_app.providers.requests.post") as post:
                    post.return_value.json.return_value = {"response": "ok"}
                    post.return_value.raise_for_status.return_value = None
                    self.assertEqual(providers.generate_llm("test"), "ok")
                    self.assertEqual(post.call_args.kwargs["json"]["options"]["num_gpu"], 999)
                    self.assertNotIn("num_ctx", post.call_args.kwargs["json"]["options"])

    @patch("brain_app.providers.requests.post")
    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    def test_strict_ollama_chat_requests_all_gpu_layers_without_context_override(self, post):
        response = post.return_value
        response.json.return_value = {"message": {"content": "GPU"}}
        response.raise_for_status.return_value = None
        providers._chat_ollama("fm3-nothink:latest", [{"role": "user", "content": "test"}], [])
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["options"]["num_gpu"], 999)
        self.assertNotIn("num_ctx", payload["options"])
        self.assertTrue(post.call_args.kwargs["stream"])
        response.close.assert_called_once()


class CustomProviderTests(SimpleTestCase):
    def test_rejects_plain_http_public_endpoint(self):
        with self.assertRaises(ValueError):
            providers._valid_custom_base_url("http://api.example.com/v1")

    def test_accepts_https_and_local_http_endpoint(self):
        self.assertEqual(providers._valid_custom_base_url("https://api.example.com/v1"), "https://api.example.com/v1")
        self.assertEqual(providers._valid_custom_base_url("http://127.0.0.1:1234/v1"), "http://127.0.0.1:1234/v1")

    def test_rejects_url_with_embedded_credentials(self):
        with self.assertRaises(ValueError):
            providers._valid_custom_base_url("https://user:secret@example.com/v1")

    def test_saves_custom_provider_secret_with_restricted_permissions(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(providers.settings, "BASE_DIR", Path(temp)), patch.dict(os.environ, {}, clear=True), patch.dict(providers.PROVIDERS["custom_openai"]):
            result = providers.simpan_custom_provider(
                "Test Gateway", "https://api.example.com/v1", "model-x", "test-secret"
            )
            env_file = Path(temp) / ".env"
            self.assertEqual(result["provider"], "custom_openai")
            self.assertEqual(stat.S_IMODE(env_file.stat().st_mode), 0o600)
            saved = env_file.read_text()
            self.assertIn("SIFO_CUSTOM_API_KEY=test-secret\n", saved)
            self.assertTrue(saved.endswith("\n"))
            self.assertNotIn("\\nSIFO_CUSTOM_API", saved)
            self.assertNotIn("test-secret", str(providers.status_custom_provider()))

    def test_custom_provider_is_available_for_model_selection_without_api_key(self):
        with patch.dict(os.environ, {
            "SIFO_CUSTOM_API_BASE_URL": "http://127.0.0.1:1234/v1",
            "SIFO_CUSTOM_API_MODEL": "local-model",
        }, clear=True):
            with patch.dict(providers.PROVIDERS["custom_openai"], {"models": ["local-model"], "base_url": "http://127.0.0.1:1234/v1"}):
                self.assertEqual(providers._api_key("custom_openai"), "")

    @patch("brain_app.providers.requests.post")
    def test_connection_probe_uses_saved_openai_compatible_endpoint(self, post):
        response = post.return_value
        response.status_code = 200
        response.json.return_value = {"choices": [{"message": {"content": "OK"}}]}
        with patch.dict(os.environ, {
            "SIFO_CUSTOM_API_LABEL": "Local API",
            "SIFO_CUSTOM_API_BASE_URL": "http://127.0.0.1:1234/v1",
            "SIFO_CUSTOM_API_MODEL": "local-model",
        }, clear=True), patch.dict(providers.PROVIDERS["custom_openai"], {"base_url": "http://127.0.0.1:1234/v1"}):
            result = providers.uji_custom_provider()
        self.assertTrue(result["ok"])
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:1234/v1/chat/completions")
        self.assertNotIn("Authorization", post.call_args.kwargs["headers"])


class VoiceProfileTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.models = Path(self.temp.name) / "models"
        self.models.mkdir()
        self.config = self.models / "voice_profiles.json"
        self.patches = [
            patch.object(media, "MODELS_DIR", str(self.models)),
            patch.object(media, "VOICE_CONFIG", str(self.config)),
            patch.object(media, "_voice_cache", {}),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_custom_voice_can_be_added_listed_and_removed(self):
        (self.models / "id-custom.onnx").write_bytes(b"model")
        (self.models / "id-custom.onnx.json").write_text('{"sample_rate":22050}')
        saved = media.simpan_voice_profile("Suara Hangat", "id", "id-custom.onnx")
        self.assertEqual(saved["id"], "custom-suara-hangat")
        self.assertTrue(saved["available"])
        self.assertEqual(media._voice_profile(saved["id"])["path"], "id-custom.onnx")
        self.assertTrue(media.hapus_voice_profile(saved["id"]))
        self.assertNotIn(saved["id"], [v["id"] for v in media.daftar_voice()])

    def test_voice_model_path_cannot_escape_models_directory(self):
        with self.assertRaises(ValueError):
            media._voice_path("../outside.onnx")

    def test_custom_voice_requires_model_and_config_pair(self):
        (self.models / "missing-config.onnx").write_bytes(b"model")
        with self.assertRaises(ValueError):
            media.simpan_voice_profile("Missing", "id", "missing-config.onnx")

    def test_custom_voice_accepts_additional_language_codes(self):
        (self.models / "japanese.onnx").write_bytes(b"model")
        (self.models / "japanese.onnx.json").write_text("{}")
        saved = media.simpan_voice_profile("Japanese Voice", "ja", "japanese.onnx")
        self.assertEqual(saved["language"], "ja")
        self.assertTrue(media.bahasa_voice_valid("en-US"))
        self.assertFalse(media.bahasa_voice_valid("../bad"))

    def test_builtin_voice_profiles_cannot_be_deleted(self):
        with self.assertRaises(ValueError):
            media.hapus_voice_profile("id")

    def test_missing_custom_voice_remains_visible_as_unavailable(self):
        self.config.write_text('{"custom-offline":{"label":"Offline voice","language":"id","path":"missing.onnx"}}')
        item = next(v for v in media.daftar_voice() if v["id"] == "custom-offline")
        self.assertFalse(item["available"])

    def test_voice_config_is_private(self):
        (self.models / "voice.onnx").write_bytes(b"model")
        (self.models / "voice.onnx.json").write_text("{}")
        media.simpan_voice_profile("Voice", "en", "voice.onnx")
        self.assertEqual(stat.S_IMODE(self.config.stat().st_mode), 0o600)


class KaraokeRequestRecoveryTests(SimpleTestCase):
    def setUp(self):
        with views._TTS_CACHE_LOCK:
            views._TTS_RESULT_CACHE.clear()
            views._TTS_IN_FLIGHT.clear()
            views._TTS_CACHE_BYTES = 0

    def tearDown(self):
        self.setUp()

    def _post_karaoke(self, payload):
        request = RequestFactory().post(
            "/api/suara/karaoke/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        request.user = SimpleNamespace(is_authenticated=True)
        return views.api_suara_karaoke(request)

    def test_karaoke_retry_reuses_completed_audio_for_identical_text_and_voice(self):
        payload = {
            "teks": "Halo dunia.",
            "bahasa": "id",
            "voice_id": "id",
            "engine": "piper",
        }
        timeline = [{
            "teks": "Halo dunia.",
            "mulai": 0.0,
            "selesai": 1.0,
            "indeks_mulai": 0,
            "indeks_selesai": 11,
        }]
        with patch.object(media, "daftar_voice", return_value=[{
            "id": "id", "available": True, "language": "id",
        }]), patch.object(
            media, "karaoke_wav", return_value=(b"RIFF-test-audio", timeline)
        ) as synthesize:
            first = self._post_karaoke(payload)
            retry = self._post_karaoke(payload)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(first["X-SIFO-TTS-Cache"], "MISS")
        self.assertEqual(retry["X-SIFO-TTS-Cache"], "HIT")
        self.assertEqual(
            json.loads(first.content)["audio_b64"],
            json.loads(retry.content)["audio_b64"],
        )
        synthesize.assert_called_once_with(
            "Halo dunia.", "id", "id", engine="piper",
        )

    def test_same_karaoke_request_joins_an_in_flight_synthesis(self):
        key = views._karaoke_request_key("Halo.", "id", "id", "piper")
        first_mode, _, first = views._reserve_karaoke_request(key)
        second_mode, _, second = views._reserve_karaoke_request(key)
        self.assertEqual(first_mode, "owner")
        self.assertEqual(second_mode, "waiting")
        self.assertIs(first, second)

        result = (b"RIFF-test-audio", [{"teks": "Halo."}])
        views._finish_karaoke_request(key, first, result)

        self.assertTrue(second["event"].is_set())
        self.assertEqual(second["result"], result)

    def test_karaoke_cache_key_changes_when_voice_or_engine_changes(self):
        base = views._karaoke_request_key("Halo.", "id", "voice-a", "piper")
        self.assertNotEqual(
            base, views._karaoke_request_key("Halo.", "id", "voice-b", "piper")
        )
        self.assertNotEqual(
            base, views._karaoke_request_key("Halo.", "id", "voice-a", "espeak-ng")
        )


class TTSConnectionRecoveryContractTests(SimpleTestCase):
    def test_intentional_karaoke_abort_is_not_reported_as_a_network_failure(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("if(cause?.name==='AbortError')throw cause;", source)

    def test_karaoke_network_errors_explain_safe_retry_and_cache_reuse(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("The TTS connection was interrupted.", source)
        self.assertIn("completed audio for the same text and voice will be reused.", source)
        self.assertIn("readApiJson(response)", source)

    def test_non_tts_network_errors_keep_existing_chat_recovery_message(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("This chat keeps its conversation ID; use Retry after reconnecting to check or resume it.", source)
        self.assertIn("The saved conversation can be checked and resumed with Retry.", source)

    def test_ai_answer_supports_selection_only_karaoke_in_the_karaoke_panel(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn('id="audio-play-selection"', source)
        self.assertIn("audioSelectionButton.textContent=uiLanguage()==='en'?'♫ Play Selected':'♫ Baca Blok'", source)
        self.assertIn("audioSelectionButton.title=uiLanguage()==='en'?'Read only the text selected inside one AI answer'", source)
        self.assertIn("document.addEventListener('selectionchange',syncSelectedKaraokeText)", source)
        self.assertIn("document.addEventListener('pointerdown',event=>", source)
        self.assertIn("target.closest('#audio-play-selection')", source)
        self.assertIn("const selectedText=cachedSelectedKaraokeText||extractSelectedAiSpeechText()", source)
        self.assertIn("playKaraoke(selectedText)", source)
        self.assertIn("audioSelectionButton.disabled=true", source)
        self.assertIn("play.onclick=()=>playKaraoke('',c)", source)
        self.assertNotIn("tts-selection-button", source)

    def test_selected_karaoke_text_must_be_inside_the_same_ai_message(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("function extractSelectedSpeechText(content)", source)
        self.assertIn("function extractSelectedAiSpeechText()", source)
        self.assertIn("const selection=window.getSelection?.()", source)
        self.assertIn("if(!selection||selection.isCollapsed||!selection.rangeCount)return ''", source)
        self.assertIn("const belongsToMessage=node=>node===content||content.contains(node)", source)
        self.assertIn("if(!belongsToMessage(range.startContainer)||!belongsToMessage(range.endContainer))return ''", source)
        self.assertIn("element?.closest?.('.msg-row.ai .message-content')||null", source)
        self.assertIn("if(!content||messageContentFor(range.endContainer)!==content)return ''", source)
        self.assertIn("holder.appendChild(range.cloneContents())", source)
        self.assertIn("return extractSpeechText(holder)", source)


class VoiceSynthesisTests(SimpleTestCase):
    def test_public_synthesis_functions_keep_voice_id_parameter(self):
        self.assertIn("voice_id", inspect.signature(media.karaoke_wav).parameters)
        self.assertIn("voice_id", inspect.signature(media.tts_ke_wav).parameters)

    class FakeVoice:
        config = SimpleNamespace(sample_rate=22050)

        def __init__(self):
            self.calls = []

        def synthesize_wav(self, text, wav_file):
            self.calls.append(text)
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(22050)
            wav_file.writeframes(b"\x00\x00" * 2205)

    def test_karaoke_layout_uses_visual_width_not_synthesis_chunk_edges(self):
        template = Path(__file__).parent / "templates" / "brain_app" / "index.html"
        source = template.read_text(encoding="utf-8")
        self.assertIn("Only the actual karaoke viewport width and explicit source line breaks", source)
        self.assertIn("const available=Math.max(48,display.clientWidth-horizontalPadding)", source)
        self.assertIn("textWidth(candidate)>available", source)
        self.assertNotIn("const hasMultiwordTimeline", source)

    def test_karaoke_pause_only_occurs_after_punctuation_or_paragraphs(self):
        self.assertEqual(media._karaoke_pause_after("kata berlanjut", " "), 0.0)
        self.assertEqual(
            media._karaoke_pause_after("akhir kalimat.", " "),
            media.KARAOKE_SENTENCE_PAUSE_SECONDS,
        )
        self.assertEqual(
            media._karaoke_pause_after("akhir klausa,", " "),
            media.KARAOKE_COMMA_PAUSE_SECONDS,
        )
        self.assertEqual(
            media._karaoke_pause_after("akhir paragraf", "\n\n"),
            media.KARAOKE_PARAGRAPH_PAUSE_SECONDS,
        )

    def test_karaoke_has_no_silence_at_internal_phrase_boundaries(self):
        voice = self.FakeVoice()
        text = " ".join(f"kata{index}" for index in range(65))
        with patch.object(media, "_muat_voice", return_value=voice):
            audio, timeline = media.karaoke_wav(text, "id", "custom-id")

        self.assertEqual(len(timeline), 3)
        self.assertEqual([item["jeda_sebelum"] for item in timeline], [0.0, 0.0, 0.0])
        with wave.open(io.BytesIO(audio), "rb") as wav_file:
            self.assertEqual(wav_file.getnframes(), len(voice.calls) * 2205)

    def test_karaoke_keeps_a_short_natural_pause_after_a_sentence(self):
        voice = self.FakeVoice()
        text = " ".join(f"kata{index}" for index in range(32)) + ". Lanjut sekarang."
        with patch.object(media, "_muat_voice", return_value=voice):
            _audio, timeline = media.karaoke_wav(text, "id", "custom-id")

        self.assertEqual(len(timeline), 2)
        self.assertAlmostEqual(
            timeline[1]["jeda_sebelum"],
            media.KARAOKE_SENTENCE_PAUSE_SECONDS,
            places=2,
        )

    def test_piper_initializes_wav_header_before_synthesizing_empty_phonemes(self):
        class EmptyPiperVoice:
            config = SimpleNamespace(sample_rate=22050)

            def __init__(self):
                self.set_wav_format_values = []

            def synthesize_wav(self, text, wav_file, set_wav_format=True):
                self.set_wav_format_values.append(set_wav_format)
                self.asserted_params = wav_file.getparams()
                # Simulate punctuation-only input yielding no AudioChunk.

        voice = EmptyPiperVoice()
        audio = media._sintesis_piper(voice, "...")

        self.assertEqual(voice.set_wav_format_values, [False])
        self.assertEqual(voice.asserted_params.nchannels, 1)
        self.assertEqual(voice.asserted_params.sampwidth, 2)
        self.assertEqual(voice.asserted_params.framerate, 22050)
        with wave.open(io.BytesIO(audio), "rb") as wav_file:
            self.assertEqual(wav_file.getnchannels(), 1)
            self.assertEqual(wav_file.getsampwidth(), 2)
            self.assertEqual(wav_file.getframerate(), 22050)
            self.assertEqual(wav_file.getnframes(), 0)

    def test_piper_empty_phoneme_output_supports_older_synthesize_wav_signature(self):
        class LegacyEmptyPiperVoice:
            config = SimpleNamespace(sample_rate=16000)

            def synthesize_wav(self, text, wav_file):
                self.asserted_params = wav_file.getparams()
                # Legacy Piper has no set_wav_format argument and emits no chunks.

        voice = LegacyEmptyPiperVoice()
        audio = media._sintesis_piper(voice, "---")

        self.assertEqual(voice.asserted_params.nchannels, 1)
        with wave.open(io.BytesIO(audio), "rb") as wav_file:
            self.assertEqual(wav_file.getframerate(), 16000)
            self.assertEqual(wav_file.getnframes(), 0)

    def test_karaoke_skips_piper_fragments_without_audio_and_continues_following_speech(self):
        class MixedOutputFakeVoice(self.FakeVoice):
            def synthesize_wav(self, text, wav_file):
                self.calls.append(text)
                if text.strip() == "...":
                    return
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(22050)
                wav_file.writeframes(b"\x00\x00" * 2205)

        voice = MixedOutputFakeVoice()
        text = ("kata " * 32) + "... kata akhir"
        clean_text = text.strip()
        with patch.object(media, "_muat_voice", return_value=voice):
            audio, timeline = media.karaoke_wav(text, "id", "custom-id")

        self.assertTrue(audio.startswith(b"RIFF"))
        self.assertEqual(len(voice.calls), 3)
        self.assertEqual(voice.calls[1], "...")
        self.assertEqual(len(timeline), 2)
        for item in timeline:
            self.assertEqual(
                clean_text[item["indeks_mulai"]:item["indeks_selesai"]],
                item["teks"],
            )
        self.assertGreater(timeline[1]["mulai"], timeline[0]["selesai"])

    def test_karaoke_reports_clear_error_when_all_piper_fragments_have_no_speech(self):
        class EmptyFakeVoice:
            config = SimpleNamespace(sample_rate=22050)

            def synthesize_wav(self, text, wav_file):
                return None

        with patch.object(media, "_muat_voice", return_value=EmptyFakeVoice()):
            with self.assertRaisesRegex(RuntimeError, "tidak menghasilkan audio yang bisa dibacakan"):
                media.karaoke_wav("... ---", "id", "custom-id")

    def test_karaoke_accepts_voice_id_and_preserves_exact_text_offsets(self):
        voice = self.FakeVoice()
        text = "Halo,   dunia!\nIni tes karaoke."
        with patch.object(media, "_muat_voice", return_value=voice) as load:
            audio, timeline = media.karaoke_wav(text, "id", "custom-id")
        load.assert_called_once_with("custom-id", "id")
        self.assertTrue(audio.startswith(b"RIFF"))
        self.assertTrue(all(text[item["indeks_mulai"]:item["indeks_selesai"]] == item["teks"] for item in timeline))
        self.assertEqual(timeline[0]["indeks_mulai"], 0)
        self.assertEqual(timeline[-1]["indeks_selesai"], len(text.strip()))
        self.assertTrue(all(item["selesai"] > item["mulai"] for item in timeline))

    def test_tts_accepts_voice_id_and_does_not_silently_truncate_text(self):
        voice = self.FakeVoice()
        text = "kata " * 3000
        with patch.object(media, "_muat_voice", return_value=voice) as load:
            audio = media.tts_ke_wav(text, "id", "custom-id")
        load.assert_called_once_with("custom-id", "id")
        self.assertEqual(voice.calls, [text.strip()])
        self.assertGreater(len(text), 12000)
        self.assertTrue(audio.startswith(b"RIFF"))

    def test_karaoke_rejects_empty_text(self):
        with self.assertRaises(ValueError):
            media.karaoke_wav("   ")

    def test_karaoke_synthesizes_long_text_in_bounded_phrases_without_truncation(self):
        voice = self.FakeVoice()
        text = "kata " * 3000
        clean_text = text.strip()
        with patch.object(media, "_muat_voice", return_value=voice):
            audio, timeline = media.karaoke_wav(text, "id", "custom-id")

        self.assertTrue(audio.startswith(b"RIFF"))
        self.assertGreater(len(clean_text), 12000)
        self.assertEqual(sum(len(call.split()) for call in voice.calls), 3000)
        self.assertLess(len(voice.calls), 3000)
        self.assertTrue(all(len(call.split()) <= 32 for call in voice.calls))
        self.assertTrue(all(
            clean_text[item["indeks_mulai"]:item["indeks_selesai"]] == item["teks"]
            for item in timeline
        ))
        self.assertEqual(timeline[0]["indeks_mulai"], 0)
        self.assertEqual(timeline[-1]["indeks_selesai"], len(clean_text))

    def test_karaoke_api_accepts_text_longer_than_12000_characters(self):
        text = "kata " * 2600
        request = RequestFactory().post(
            "/api/suara/karaoke/",
            data=json.dumps({
                "teks": text, "bahasa": "id", "voice_id": "id-test", "engine": "piper",
            }),
            content_type="application/json",
            HTTP_HOST="localhost",
        )
        voice = {"id": "id-test", "language": "id", "available": True}
        with patch.object(media, "bahasa_voice_valid", return_value=True), \
             patch.object(media, "daftar_voice", return_value=[voice]), \
             patch.object(media, "karaoke_wav", return_value=(b"RIFFaudio", [{
                 "mulai": 0.0, "selesai": 1.0, "teks": "kata",
                 "indeks_mulai": 0, "indeks_selesai": 4,
             }])) as synthesize:
            response = views.api_suara_karaoke(request)

        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(text), 12000)
        synthesize.assert_called_once_with(text, "id", "id-test", engine="piper")

    def test_tts_rejects_voice_from_a_different_language(self):
        with patch.object(media, "daftar_voice", return_value=[
            {"id": "id", "label": "Indonesian", "language": "id", "available": True},
            {"id": "en", "label": "English", "language": "en", "available": True},
        ]):
            with self.assertRaisesRegex(ValueError, "bukan en"):
                media._voice_profile("id", "en")



class DebateValidationTests(SimpleTestCase):
    @patch.object(debat, "daftar_otak_tersedia", return_value=["ollama::one", "ollama::two"])
    def test_rejects_unknown_participant_instead_of_starting_partial_debate(self, _available):
        with self.assertRaises(ValueError):
            debat.mulai_debat("Topik", ["ollama::one", "unknown::model"])

    def test_rejects_non_string_topic(self):
        with self.assertRaises(ValueError):
            debat.mulai_debat(123, ["ollama::one", "ollama::two"])

    @patch.object(debat, "daftar_otak_tersedia", return_value=["ollama::one", "ollama::two"])
    @patch.object(debat.threading, "Thread")
    def test_starts_valid_debate_with_two_available_models(self, thread, _available):
        thread.return_value.start.return_value = None
        debate_id = debat.mulai_debat("Topik valid", ["ollama::one", "ollama::two"], 2)
        self.assertTrue(debate_id)
        thread.assert_called_once()
        thread.return_value.start.assert_called_once()

class ChatResponseLanguageTests(SimpleTestCase):
    def test_english_request_overrides_indonesian_interface(self):
        from .services import _chat_system_prompt, _resolve_chat_response_language

        language = _resolve_chat_response_language("id", "Please answer fully in English.")
        self.assertEqual(language, "en")
        prompt = _chat_system_prompt(language)
        self.assertIn("STRICT RESPONSE LANGUAGE", prompt)
        self.assertIn("Table of Contents", prompt)
        self.assertIn("Never use Indonesian labels", prompt)

    def test_indonesian_request_overrides_english_interface(self):
        from .services import _resolve_chat_response_language

        self.assertEqual(
            _resolve_chat_response_language("en", "Tolong jawab seluruhnya dalam bahasa Indonesia."),
            "id",
        )

    def test_interface_language_is_used_when_no_explicit_language_is_requested(self):
        from .services import _resolve_chat_response_language

        self.assertEqual(_resolve_chat_response_language("en", "Explain this topic."), "en")
        self.assertEqual(_resolve_chat_response_language("id", "Jelaskan topik ini."), "id")
