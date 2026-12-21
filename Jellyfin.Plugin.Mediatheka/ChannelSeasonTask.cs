using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Jellyfin.Data.Enums;
using MediaBrowser.Controller.Entities;
using MediaBrowser.Controller.Entities.TV;
using MediaBrowser.Controller.Library;
using MediaBrowser.Controller.Providers;
using MediaBrowser.Model.IO;

namespace Jellyfin.Plugin.Mediatheka
{
    /// <summary>Reconciles seasons after Jellyfin has parsed episode filenames.</summary>
    public sealed class ChannelSeasonTask : ILibraryPostScanTask
    {
        private readonly IFileSystem _fileSystem;

        /// <summary>Initializes a new instance of the <see cref="ChannelSeasonTask"/> class.</summary>
        /// <param name="fileSystem">Jellyfin's file system.</param>
        public ChannelSeasonTask(IFileSystem fileSystem)
        {
            _fileSystem = fileSystem;
        }

        /// <inheritdoc />
        public async Task Run(IProgress<double> progress, CancellationToken cancellationToken)
        {
            var plugin = Plugin.Instance;
            var title = plugin?.Configuration.CollectionTitle;
            if (plugin == null || string.IsNullOrWhiteSpace(title))
            {
                return;
            }

            var library = plugin.LibraryManager;
            foreach (var folder in library.GetUserRootFolder().Children.OfType<CollectionFolder>())
            {
                if (!string.Equals(folder.Name, title, StringComparison.OrdinalIgnoreCase))
                {
                    continue;
                }

                var episodes = library.GetItemList(new InternalItemsQuery
                {
                    ParentId = folder.Id,
                    Recursive = true,
                    IncludeItemTypes = new[] { BaseItemKind.Episode },
                    IsVirtualItem = false
                });

                foreach (var group in episodes.OfType<Episode>().Where(NeedsCorrection).GroupBy(e => e.SeriesId))
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    if (library.GetItemById(group.Key) is not Series series)
                    {
                        continue;
                    }

                    foreach (var episode in group)
                    {
                        episode.ParentIndexNumber = episode.PremiereDate!.Value.Year;
                        // Jellyfin checks for empty seasons before assigning the new season ID.
                        episode.SeasonId = Guid.Empty;
                        await episode.UpdateToRepositoryAsync(ItemUpdateType.MetadataEdit, cancellationToken).ConfigureAwait(false);
                    }

                    // Let Jellyfin reconcile season links and empty virtual seasons without fetching metadata.
                    var options = new MetadataRefreshOptions(new DirectoryService(_fileSystem))
                    {
                        MetadataRefreshMode = MetadataRefreshMode.None,
                        ImageRefreshMode = MetadataRefreshMode.None
                    };
                    await series.RefreshMetadata(options, cancellationToken).ConfigureAwait(false);
                }
            }

            progress.Report(100);
        }

        private static bool NeedsCorrection(Episode episode) =>
            episode.PremiereDate is DateTime published && published != default
            && (episode.ParentIndexNumber != published.Year || episode.SeasonId == Guid.Empty)
            && episode.ProviderIds.TryGetValue(Constants.ProviderName, out var id)
            && id is { Length: 11 }
            && Path.GetFileName(Path.GetDirectoryName(episode.Path)) is { Length: 24 } channel
            && channel.StartsWith("UC", StringComparison.Ordinal)
            && string.Equals(id, Path.GetFileNameWithoutExtension(episode.Path), StringComparison.Ordinal);
    }
}
