import { useEffect, useState } from "react"
import type {
  Faction,
  GetInstancesResponse,
  Instance,
} from "../shared/types.ts"
import { filterInstanceFaction } from "../shared/utils.ts"
import { Paper, SegmentedControl, Select, Stack } from "@mantine/core"
import { ItemPicker } from "./item-picker.tsx"
import { instanceFilter, instanceOrder, renderInstance } from "./instances.tsx"
import { useNavigate } from "react-router"

export const LootBrowser = (
  { itemPickerOpen = false }: { itemPickerOpen?: boolean },
) => {
  const [instances, setInstances] = useState<Instance[]>([])
  const [instanceId, setInstanceId] = useState<number>()
  const [worldBoss, setWorldBoss] = useState(false)
  const [faction, setFaction] = useState<Faction | undefined>()

  const navigate = useNavigate()

  useEffect(() => {
    fetch("/api/instances")
      .then((r) => r.json())
      .then((j: GetInstancesResponse) => {
        if (j.error) {
          alert(j.error.message)
        } else if (j.data) {
          setInstances(
            j.data.sort((a, b) =>
              instanceOrder.indexOf(a.name) - instanceOrder.indexOf(b.name)
            ),
          )
        }
      })
  }, [])

  useEffect(() => {
    if (!itemPickerOpen) {
      setInstanceId(undefined)
    }
  }, [itemPickerOpen])

  const instance = instances.find((instance) => instance.id == instanceId)

  return (
    <Paper shadow="sm" p="sm">
      <Stack gap="md">
        <SegmentedControl
          defaultValue=""
          data={["Raid", "World Boss"]}
          size="md"
          withItemsBorders={false}
          value={worldBoss ? "World Boss" : "Raid"}
          onChange={(value: string) => setWorldBoss(value == "World Boss")}
        />
        <Select
          withAsterisk={instanceId == undefined}
          searchable
          placeholder="Select instance"
          maxDropdownHeight={1000}
          value={instanceId?.toString() || null}
          data={instances?.filter((e) => e.raid != worldBoss).map((e) => {
            return { value: e.id.toString(), label: e.name }
          })}
          renderOption={renderInstance(instances)}
          filter={instanceFilter(instances)}
          onChange={(v) => {
            setInstanceId(Number(v))
            if (!itemPickerOpen) navigate("items")
          }}
        />
      </Stack>
      {instance?.items.some((i) => i.faction)
        ? (
          <SegmentedControl
            mt="md"
            fullWidth
            data={[
              { value: "any", label: "Both factions" },
              { value: "alliance", label: "Alliance" },
              { value: "horde", label: "Horde" },
            ]}
            withItemsBorders={false}
            value={faction || "any"}
            onChange={(value: string) =>
              setFaction(value == "any" ? undefined : value as Faction)}
          />
        )
        : null}
      {instance
        ? (
          <ItemPicker
            itemPickerOpen={itemPickerOpen}
            instance={filterInstanceFaction(instance, faction)}
          />
        )
        : null}
    </Paper>
  )
}
