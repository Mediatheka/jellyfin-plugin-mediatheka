#:project ../Jellyfin.Plugin.Mediatheka/Jellyfin.Plugin.Mediatheka.csproj
#:property PublishAot=false
#:property AssemblyName=Mediatheka.SeasonTests

using System;
using Jellyfin.Plugin.Mediatheka;
using MediaBrowser.Controller.Entities.TV;
using static Jellyfin.Plugin.Mediatheka.ChannelSeasonTask;

const string video = "aS4X1JfX6_Q";
var seriesId = Guid.NewGuid();
var season = new Season { Id = Guid.NewGuid(), SeriesId = seriesId, IndexNumber = 2021 };
var episode = new Episode
{
    Path = $"/archive/UCabcdefghijklmnopqrstuv/{video}.mp4",
    SeriesId = seriesId,
    SeasonId = season.Id,
    ParentIndexNumber = 2021,
    PremiereDate = new DateTime(2021, 6, 5)
};
episode.ProviderIds[Constants.ProviderName] = video;

void Expect(Repair expected, string scenario)
{
    var actual = GetRepair(episode, season);
    if (actual != expected)
    {
        throw new InvalidOperationException($"{scenario}: expected {expected}, got {actual}");
    }
}

Expect(Repair.None, "Correct episode");
season.IsVirtualItem = true;
Expect(Repair.RefreshSeries, "Hidden year");
season.IsVirtualItem = false;
season.IndexNumber = 4;
Expect(Repair.RelinkEpisode, "Stale link after correcting the number");
season.IndexNumber = 2021;
season.SeriesId = Guid.NewGuid();
Expect(Repair.RelinkEpisode, "Wrong series");
season.SeriesId = seriesId;
if (GetRepair(episode, null) != Repair.RelinkEpisode)
{
    throw new InvalidOperationException("Missing season");
}

episode.ParentIndexNumber = 4;
Expect(Repair.RelinkEpisode, "Parsed season");
episode.ProviderIds.Clear();
Expect(Repair.None, "Unrelated episode");
episode.ProviderIds["YouTube Archivar"] = video;
Expect(Repair.RelinkEpisode, "Legacy provider");
episode.ProviderIds[Constants.ProviderName] = "differentID";
Expect(Repair.None, "Conflicting current ID");
episode.ProviderIds[Constants.ProviderName] = video;
episode.IsVirtualItem = true;
Expect(Repair.None, "Virtual episode");
episode.IsVirtualItem = false;
episode.PremiereDate = null;
Expect(Repair.None, "Missing date");
Console.WriteLine("Season repair checks passed");
