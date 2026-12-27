using System;
using System.Diagnostics.CodeAnalysis;
using System.IO;
using System.Linq;
using MediaBrowser.Controller.Entities;

namespace Jellyfin.Plugin.Mediatheka.Utilities
{
    /// <summary>
    /// Class containing common utils.
    /// </summary>
    public static class Utils
    {
        /// <summary>
        /// Formats episodes and series descriptions replacing newlines with br tags.
        /// </summary>
        /// <param name="description">String to format.</param>
        /// <returns>A string with \n replaced by br tags.</returns>
        public static string FormatDescription(string description)
        {
            if (description == null)
            {
                return string.Empty;
            }

            var maxLength = 500;
            if (Plugin.Instance != null)
            {
                maxLength = Plugin.Instance.Configuration.MaxDescriptionLength;
            }

            if (description.Length > maxLength)
            {
                description = description.Substring(0, maxLength);
            }

            description = description.Replace("\n", "<br>", System.StringComparison.CurrentCulture);

            return description;
        }

        /// <summary>
        /// Gets video name from file path on the disk.
        /// </summary>
        /// <param name="path">File path on disk.</param>
        /// <returns>The video name.</returns>
        public static string GetVideoNameFromPath(string path)
        {
            return path.Split(DetectDirectorySeparator(path)).Last().Split(".").First();
        }

        /// <summary>
        /// Gets channel name from directory path on the disk.
        /// </summary>
        /// <param name="path">Directory path on disk.</param>
        /// <returns>The channel name.</returns>
        public static string GetChannelNameFromPath(string path)
        {
            return path.Split(DetectDirectorySeparator(path)).Last();
        }

        /// <summary>
        /// Checks whether the Jellyfin item belongs to the configured archive library.
        /// </summary>
        /// <param name="item">Jellyfin item.</param>
        /// <returns>True when the item belongs to the configured archive library.</returns>
        public static bool IsArchiveItem(BaseItem item)
        {
            var plugin = Plugin.Instance;
            if (string.IsNullOrWhiteSpace(plugin?.Configuration.CollectionTitle))
            {
                return false;
            }

            return plugin.LibraryManager.GetCollectionFolders(item).Exists(folder =>
                string.Equals(folder.Name, plugin.Configuration.CollectionTitle, StringComparison.OrdinalIgnoreCase));
        }

        /// <summary>
        /// Checks whether a server image URL can be fetched safely.
        /// </summary>
        /// <param name="url">Image URL returned by the server.</param>
        /// <returns>True when the image URL is non-empty.</returns>
        public static bool HasImageUrl([NotNullWhen(true)] string? url)
        {
            return !string.IsNullOrWhiteSpace(url);
        }

        /// <summary>Checks a metadata path against its indexed library item.</summary>
        /// <param name="path">Media path.</param>
        /// <param name="isFolder">Whether to look up a series directory or an episode file.</param>
        /// <returns>Whether it belongs to the configured library.</returns>
        public static bool IsArchivePath(string path, bool isFolder)
        {
            if (string.IsNullOrWhiteSpace(path) || Plugin.Instance == null)
            {
                return false;
            }

            var item = Plugin.Instance.LibraryManager.FindByPath(path, isFolder);
            return item != null && IsArchiveItem(item);
        }

        /// <summary>Checks whether a folder is named after a YouTube channel ID.</summary>
        /// <param name="path">Folder path.</param>
        /// <returns>Whether the folder name has the form of a channel ID.</returns>
        public static bool IsChannelFolder(string? path)
        {
            return Path.GetFileName(path) is { Length: 24 } name && name.StartsWith("UC", StringComparison.Ordinal);
        }

        /// <summary>Checks whether a file is an archived video named after its YouTube video ID.</summary>
        /// <param name="path">File path.</param>
        /// <returns>Whether the file name has the form of a video ID with the archive's extension.</returns>
        public static bool IsVideoFile(string path)
        {
            return Path.GetFileNameWithoutExtension(path).Length == 11
                && string.Equals(Path.GetExtension(path), ".mp4", StringComparison.OrdinalIgnoreCase);
        }

        private static char DetectDirectorySeparator(string path)
        {
            int backslashCount = path.Count(c => c == '\\');
            int forwardSlashCount = path.Count(c => c == '/');

            if (backslashCount > forwardSlashCount)
            {
                return '\\'; // Windows directory separator
            }
            else
            {
                return '/'; // Unix directory separator
            }
        }
    }
}
