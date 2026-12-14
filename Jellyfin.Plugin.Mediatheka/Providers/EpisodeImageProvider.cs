using System;
using System.Collections.Generic;
using System.Data;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Jellyfin.Plugin.Mediatheka.Server;
using Jellyfin.Plugin.Mediatheka.Utilities;
using MediaBrowser.Controller.Entities;
using MediaBrowser.Controller.Entities.TV;
using MediaBrowser.Controller.Providers;
using MediaBrowser.Model.Entities;
using MediaBrowser.Model.Providers;
using Microsoft.Extensions.Logging;

namespace Jellyfin.Plugin.Mediatheka.Providers
{
    /// <summary>
    /// Image provider for the configured archive library.
    /// </summary>
    public class EpisodeImageProvider : IRemoteImageProvider
    {
        private ILogger _logger;

        /// <summary>
        /// Initializes a new instance of the <see cref="EpisodeImageProvider"/> class.
        /// </summary>
        public EpisodeImageProvider()
        {
            if (Plugin.Instance == null)
            {
                throw new DataException("The plugin is not initialized.");
            }
            else
            {
                _logger = Plugin.Instance.Logger;
            }
        }

        /// <summary>
        /// Gets the provider name.
        /// </summary>
        public string Name => Constants.ProviderName;

        /// <inheritdoc />
        public bool Supports(BaseItem item) => item is Episode;

        /// <inheritdoc />
        public IEnumerable<ImageType> GetSupportedImages(BaseItem item)
        {
            return new[] { ImageType.Primary };
        }

        /// <inheritdoc />
        public async Task<IEnumerable<RemoteImageInfo>> GetImages(BaseItem item, CancellationToken cancellationToken)
        {
            // Jellyfin probes Supports with an unparented item when listing library options.
            if (!Utils.IsArchiveItem(item))
            {
                return Array.Empty<RemoteImageInfo>();
            }

            var list = new List<RemoteImageInfo>();
            var serverApi = ServerApi.GetInstance();
            var videoId = Utils.GetVideoNameFromPath(item.Path);
            var video = await serverApi.GetVideo(videoId, cancellationToken).ConfigureAwait(true);
            if (_logger.IsEnabled(LogLevel.Debug))
            {
                _logger.LogDebug("Getting images for video: {Title} ({Id})", video?.Title, videoId);
            }

            if (video != null && Utils.HasImageUrl(video.VidThumbUrl))
            {
                list.Add(new RemoteImageInfo
                {
                    ProviderName = Name,
                    Type = ImageType.Primary,
                    Url = serverApi.NormalizeImage(video.VidThumbUrl)
                });
            }

            return list;
        }

        /// <inheritdoc />
        public async Task<HttpResponseMessage> GetImageResponse(string url, CancellationToken cancellationToken)
        {
            if (Plugin.Instance == null)
            {
                throw new DataException("The plugin is not initialized.");
            }
            else
            {
                if (!Utils.HasImageUrl(url))
                {
                    throw new HttpRequestException("The server returned an empty image URL.");
                }

                return await ServerApi.GetInstance().GetImage(url, cancellationToken).ConfigureAwait(false);
            }
        }
    }
}
