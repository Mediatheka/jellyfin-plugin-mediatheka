namespace Jellyfin.Plugin.Mediatheka.Configuration;

/// <summary>
/// How episodes are numbered within a season.
/// </summary>
public enum NumberingScheme
{
    /// <summary>
    /// Saved by earlier releases, where it meant no numbering. Now numbered by publication date like
    /// <see cref="YYYYMMDD"/>, so an installation that never chose a scheme keeps its seasons in order.
    /// </summary>
    Default,

    /// <summary>
    /// By publication date as YYYYMMDD (20250804 for 2025-08-04).
    /// </summary>
    YYYYMMDD,

    /// <summary>
    /// No numbering; Jellyfin orders the episodes itself.
    /// </summary>
    None,
}
