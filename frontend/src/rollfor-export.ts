import type { Raid, SrPlus } from "../shared/types.ts"
import { sumSrPlus } from "../shared/utils.ts"
import { Base64 } from "js-base64"

export const rollForExport = (
  raid: Raid,
  srPluses?: SrPlus[],
) => (Base64.encode(JSON.stringify({
  metadata: {
    id: raid.id,
    origin: globalThis.location.hostname,
  },
  softreserves: raid.attendees.map((attendee) => ({
    name: attendee.character.name,
    items: attendee.softReserves.map((sr) => {
      const bonus = srPluses
        ? sumSrPlus(
          srPluses.filter((srPlus) =>
            srPlus.characterName == attendee.character.name &&
            srPlus.itemId == sr.itemId
          ),
        )
        : 0
      // RollFor treats any number, 0 included, as an SR+ bonus, so leave it out when empty.
      return { id: sr.itemId, sr_plus: bonus > 0 ? bonus : undefined }
    }),
  })),
  hardreserves: raid.hardReserves.map((id) => ({
    id,
  })),
})))