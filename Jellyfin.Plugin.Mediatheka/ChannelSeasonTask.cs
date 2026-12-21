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

        internal enum Repair
        {
            None,
            RefreshSeries,
            RelinkEpisode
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

                var items = library.GetItemList(new InternalItemsQuery
                {
                    ParentId = folder.Id,
                    Recursive = true,
                    IncludeItemTypes = new[] { BaseItemKind.Episode, BaseItemKind.Season }
                });

                var seasons = items.OfType<Season>().ToDictionary(s => s.Id);
                var repairs = items.OfType<Episode>().Select(episode =>
                {
                    seasons.TryGetValue(episode.SeasonId, out var season);
                    return (Episode: episode, Action: GetRepair(episode, season));
                });

                foreach (var group in repairs.Where(r => r.Action != Repair.None).GroupBy(r => r.Episode.SeriesId))
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    if (library.GetItemById(group.Key) is not Series series)
                    {
                        continue;
                    }

                    foreach (var (episode, action) in group)
                    {
                        if (action != Repair.RelinkEpisode)
                        {
                            continue;
                        }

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

        internal static Repair GetRepair(Episode episode, Season? season)
        {
            if (episode.IsVirtualItem || episode.PremiereDate is not DateTime published || published == default
                || !IsChannelVideo(episode))
            {
                return Repair.None;
            }

            // Editing the year in Jellyfin can leave the original season link in place.
            if (episode.ParentIndexNumber != published.Year || season == null
                || season.SeriesId != episode.SeriesId || season.IndexNumber != published.Year)
            {
                return Repair.RelinkEpisode;
            }

            return season.IsVirtualItem ? Repair.RefreshSeries : Repair.None;
        }

        private static bool IsChannelVideo(Episode episode) =>
            (episode.ProviderIds.TryGetValue(Constants.ProviderName, out var id)
                || episode.ProviderIds.TryGetValue("YouTube Archivar", out id))
            && id is { Length: 11 }
            && Path.GetFileName(Path.GetDirectoryName(episode.Path)) is { Length: 24 } channel
            && channel.StartsWith("UC", StringComparison.Ordinal)
            && string.Equals(id, Path.GetFileNameWithoutExtension(episode.Path), StringComparison.Ordinal);
    }
}
