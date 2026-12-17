import type { ComboboxItem, OptionsFilter, SelectProps } from "@mantine/core"
import { Title } from "@mantine/core"
import type { GameServer, Instance } from "../shared/types.ts"

export const SERVER_LABELS: Record<GameServer, string> = {
  forever: "WoW: Forever",
}

export const instanceOrder = [
  "Barrow Deeps",
  "Hyjal Summit",
  "Onyxia's Lair",
]

export const renderInstance: (
  instances: Instance[],
) => SelectProps["renderOption"] = (instances) =>
(
  { option },
) => {
  const instance = instances.filter((i) => i.id.toString() == option.value)[0]
  return (
    <>
      <Title order={6} w={70} style={{ whiteSpace: "nowrap", flexShrink: 0 }}>
        {instance.shortname.toUpperCase()}
      </Title>
      {instance.name}
    </>
  )
}

export const instanceFilter: (instances: Instance[]) => OptionsFilter =
  (instances) => ({ options, search }) => {
    return (options as ComboboxItem[]).filter((option) => {
      const instance = instances.find((instance) =>
        instance.id == Number(option.value)
      )
      return instance?.name.toLowerCase().includes(search.toLowerCase()) ||
        instance?.shortname.toLowerCase().includes(search.toLowerCase())
    })
  }
