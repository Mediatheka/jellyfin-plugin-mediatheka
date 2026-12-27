using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Jellyfin.Data.Enums;
using Jellyfin.Plugin.Mediatheka.Utilities;
using MediaBrowser.Controller.Entities;
using MediaBrowser.Controller.Entities.TV;
using MediaBrowser.Controller.Library;
using MediaBrowser.Controller.Providers;
using MediaBrowser.Controller.Resolvers;
using MediaBrowser.Model.IO;

namespace Jellyfin.Plugin.Mediatheka
{
    /// <summary>Resolves each video in an archive channel folder as its own episode.</summary>
    /// <remarks>
    /// Jellyfin reads episode numbers from the whole path. A channel ID such as UC…73-7… gives every video in
    /// the folder the same number, and Jellyfin then merges them as versions of one episode.
    /// </remarks>
    public sealed class ChannelVideoResolver : IItemResolver, IMultiItemResolver
    {
        /// <inheritdoc />
        public ResolverPriority Priority => ResolverPriority.Plugin;

        /// <inheritdoc />
        public BaseItem? ResolvePath(ItemResolveArgs args) => null;

        /// <inheritdoc />
        public MultiItemResolverResult ResolveMultiple(
            Folder parent,
            List<FileSystemMetadata> files,
            CollectionType? collectionType,
            IDirectoryService directoryService)
        {
            var result = new MultiItemResolverResult();
            if (collectionType != CollectionType.tvshows || !Utils.IsChannelFolder(parent.Path) || !Utils.IsArchiveItem(parent))
            {
                return result;
            }

            var videos = files.ToLookup(file => !file.IsDirectory && Utils.IsVideoFile(file.FullName));
            var isInMixedFolder = videos[true].Skip(1).Any();
            result.Items.AddRange(videos[true].Select(file => new Episode
            {
                Path = file.FullName,
                Name = Path.GetFileNameWithoutExtension(file.FullName),
                IsInMixedFolder = isInMixedFolder
            }));

            // Jellyfin resolves everything else as usual.
            result.ExtraFiles.AddRange(videos[false]);
            return result;
        }
    }
}
