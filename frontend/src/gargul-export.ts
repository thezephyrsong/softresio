import type { Instance, Raid, SrPlus } from "../shared/types.ts"
import { sumSrPlus } from "../shared/utils.ts"
import { raidIdToUrl } from "./copy-clipboard-button.tsx"
import { Base64 } from "js-base64"

// Gargul's softres import takes the same data softres.it exports:
// JSON, compressed as a zlib stream and then base64 encoded.
const compress = async (text: string) => {
  const stream = new Blob([new TextEncoder().encode(text)]).stream()
    .pipeThrough(new CompressionStream("deflate"))
  return new Uint8Array(await new Response(stream).arrayBuffer())
}

const seconds = (time: string) => Math.floor(new Date(time).getTime() / 1000)

// SR+ is per character and item, so it maps onto Gargul's per-item bonus (the plain
// "BR" button, rolled as 1+bonus to 100+bonus). The shared pool (`bonus`) stays 0.
const bonusRolls = (raid: Raid, srPluses?: SrPlus[]) => {
  if (!srPluses) return []
  return raid.attendees.flatMap((attendee) => {
    const perItemBonus: Record<string, number> = {}
    for (const sr of attendee.softReserves) {
      const bonus = sumSrPlus(
        srPluses.filter((srPlus) =>
          srPlus.characterName == attendee.character.name &&
          srPlus.itemId == sr.itemId
        ),
      )
      if (bonus > 0) perItemBonus[sr.itemId] = bonus
    }
    return Object.keys(perItemBonus).length
      ? [{ name: attendee.character.name, bonus: 0, perItemBonus }]
      : []
  })
}

export const gargulExport = async (
  raid: Raid,
  instance: Instance,
  srPluses?: SrPlus[],
) => {
  const instanceKey = instance.name.toLowerCase().replace(/[^a-z]/g, "")
  const times = raid.activityLog.map((a) => seconds(a.time))
  const json = JSON.stringify({
    metadata: {
      id: raid.id,
      url: raidIdToUrl(raid.id),
      instances: [instanceKey],
      maxReservesPerPlayer: raid.srCount,
      raidLimits: { [instanceKey]: 0 },
      disabledBosses: { [instanceKey]: [] },
      hidden: false,
      created_at: times.length ? Math.min(...times) : seconds(raid.time),
      updated_at: times.length ? Math.max(...times) : seconds(raid.time),
      raidStartsAt: seconds(raid.time),
      lockedAt: null,
      discordUrl: "",
      note: raid.description || null,
      bonusrolls_reserved_only: true,
      bonusrolls_consumed_on_use: false,
    },
    softreserves: raid.attendees.map((attendee) => ({
      name: attendee.character.name,
      class: attendee.character.class.toLowerCase(),
      note: null,
      items: attendee.softReserves.map((sr, order) => ({
        id: sr.itemId,
        note: sr.comment || "",
        order,
      })),
    })),
    hardreserves: raid.hardReserves.map((id) => ({ id, for: "", note: "" })),
    bonusrolls: bonusRolls(raid, srPluses),
  })
  return Base64.fromUint8Array(await compress(json))
}