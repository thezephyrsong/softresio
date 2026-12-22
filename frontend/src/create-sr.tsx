import { useEffect, useState } from "react"
import type {
  Attendee,
  Character,
  CharacterWithId,
  CreateSrRequest,
  CreateSrResponse,
  GetCharactersResponse,
  Instance,
  Raid,
  User,
} from "../shared/types.ts"
import {
  Autocomplete,
  Button,
  Group,
  Paper,
  Select,
  Stack,
  Text,
  TextInput,
} from "@mantine/core"
import { classes } from "./class.tsx"
import "../css/tooltip.css"
import { ItemSelect } from "./item-select.tsx"
import {
  ClassIcon,
  renderClass,
  renderClassSpec,
  renderSpec,
} from "./class.tsx"
import { deepEqual } from "fast-equals"
import { modals } from "@mantine/modals"
import { formatCharacterName } from "../shared/utils.ts"

export const CreateSr = (
  { instance, raid, loadRaid, user, itemPickerOpen, targetUser, onDone }: {
    instance: Instance
    raid: Raid
    loadRaid: (raid?: Raid) => void
    user: User
    itemPickerOpen: boolean
    targetUser?: User // admins: edit this raider (or add a new one) instead of yourself
    onDone?: () => void
  },
) => {
  const subject = targetUser ?? user
  const [selectedClass, setSelectedClass] = useState<string | null>()
  const [selectedSpec, setSelectedSpec] = useState<string | null>()
  // WoW: Forever characters have a first name and a surname, entered in two boxes
  const [firstName, setFirstName] = useState("")
  const [surname, setSurname] = useState("")
  const characterName = firstName && surname ? `${firstName} ${surname}` : ""
  const formatNamePart = (name: string) =>
    formatCharacterName(name).replace(/ /g, "")
  const setCharacterName = (name: string) => {
    const [first, ...rest] = name.trim().split(" ")
    setFirstName(formatNamePart(first || ""))
    setSurname(formatNamePart(rest.join("")))
  }
  const [selectedItemIds, setSelectedItemIds] = useState<number[]>([])
  const [myCharacters, setMyCharacters] = useState<CharacterWithId[]>([])

  const srCounter = new Map()
  for (const attendee of raid.attendees) {
    for (const sr of attendee.softReserves) {
      srCounter.set(sr.itemId, (srCounter.get(sr.itemId) || 0) + 1)
    }
  }

  const submitSr = () => {
    if (
      selectedClass == undefined || selectedSpec == undefined ||
      characterName == undefined
    ) {
      return
    }
    const character: Character = {
      name: characterName,
      class: selectedClass,
      spec: selectedSpec,
    }
    const request: CreateSrRequest = {
      raidId: raid.id,
      character,
      selectedItemIds: (selectedItemIds.length == 0) ? [0] : selectedItemIds,
      forUser: targetUser,
    }
    fetch("/api/sr/create", { method: "POST", body: JSON.stringify(request) })
      .then((r) => r.json())
      .then((j: CreateSrResponse) => {
        if (j.error) {
          alert(j.error.message)
        } else if (j.data) {
          loadRaid(j.data)
          onDone?.()
        }
      })
  }

  const findAttendeeMe = (): Attendee | undefined =>
    raid.attendees.filter((attendee) =>
      attendee.user.userId === subject.userId
    )[0]

  const srChanged = () => {
    const attendeeMe = findAttendeeMe()
    if (!attendeeMe) return true
    const a = {
      class: attendeeMe.character.class,
      spec: attendeeMe.character.spec,
      name: attendeeMe.character.name,
      softReserves: attendeeMe.softReserves.filter((sr) => sr.itemId != 0).map((
        softReserve,
      ) => softReserve.itemId).sort(),
    }
    const b = {
      class: selectedClass,
      spec: selectedSpec,
      name: characterName,
      softReserves: selectedItemIds.sort(),
    }
    return !deepEqual(a, b)
  }

  const loadCharacters = () => {
    fetch(`/api/characters`).then((r) => r.json()).then(
      (j: GetCharactersResponse) => {
        if (j.error) {
          alert(j.error.message)
        } else if (j.data) {
          setMyCharacters(
            j.data.map((character) => ({ character, id: crypto.randomUUID() })),
          )
        }
      },
    )
  }

  useEffect(() => {
    loadCharacters()
    const attendeeMe = findAttendeeMe()
    setSelectedClass(attendeeMe?.character.class)
    setSelectedSpec(attendeeMe?.character.spec)
    setCharacterName(attendeeMe?.character.name || "")
    setSelectedItemIds(
      attendeeMe?.softReserves.filter((sr) => sr.itemId != 0).map((sr) =>
        sr.itemId
      ) || [],
    )
  }, [subject.userId])

  const openConfirmSrsModal = () =>
    modals.openConfirmModal({
      title: "Are you sure?",
      centered: true,
      children: (
        <Text size="sm">
          You are allowed to reserve {raid.srCount}{" "}
          item{raid.srCount == 1 ? "" : "s"}, but you{" "}
          {selectedItemIds.length == 0
            ? "haven't reserved any."
            : `have only reserved ${selectedItemIds.length}.`}
        </Text>
      ),
      labels: { confirm: "Confirm", cancel: "Cancel" },
      onCancel: () => console.log("Cancel"),
      onConfirm: submitSr,
    })

  return (
    <Paper shadow="sm" p="sm">
      <Stack>
        <Group grow wrap="nowrap" align="flex-start">
          <Autocomplete
            withAsterisk={!firstName}
            value={firstName}
            onFocus={loadCharacters} // because people are testing it and want to see their new signup
            onChange={(value) =>
              // picking a saved character (or pasting a full name) sends both names here
              value.trim().includes(" ")
                ? setCharacterName(value)
                : setFirstName(formatNamePart(value))}
            onOptionSubmit={(value) => {
              const choice = myCharacters.filter((c) => c.id == value)[0]
              setSelectedSpec(choice.character.spec)
              setSelectedClass(choice.character.class)
              setCharacterName(choice.character.name)
            }}
            renderOption={renderClassSpec(myCharacters)}
            maxLength={15}
            label="First name"
            placeholder="First name"
            data={myCharacters.map((e) => ({
              label: e.character.name,
              value: e.id,
            }))}
          />
          <TextInput
            withAsterisk={!surname}
            value={surname}
            onChange={(event) =>
              setSurname(formatNamePart(event.currentTarget.value))}
            maxLength={15}
            label="Surname"
            placeholder="Surname"
          />
        </Group>
        <Group wrap="nowrap">
          <Select
            placeholder="Class"
            searchable
            withAsterisk={!selectedClass}
            value={selectedClass}
            onChange={(value) => {
              setSelectedSpec(null)
              setSelectedClass(value)
            }}
            data={Object.keys(classes)}
            label="Class"
            renderOption={renderClass(selectedClass || undefined)}
            leftSection={<ClassIcon xclass={selectedClass} />}
            leftSectionPointerEvents="none"
          />
          <Select
            placeholder="Specialization"
            withAsterisk={!selectedSpec}
            disabled={!selectedClass}
            onChange={setSelectedSpec}
            value={selectedSpec}
            data={selectedClass ? classes[selectedClass] : []}
            renderOption={selectedClass
              ? renderSpec(selectedClass, selectedSpec)
              : undefined}
            leftSection={
              <ClassIcon xclass={selectedClass} spec={selectedSpec} />
            }
            leftSectionPointerEvents="none"
            label="Specialization"
          />
        </Group>
        <ItemSelect
          withAsterisk={false}
          label="Items"
          value={selectedItemIds}
          onChange={setSelectedItemIds}
          instance={instance}
          selectedClass={selectedClass}
          user={user}
          attendees={raid.attendees}
          itemLimit={raid.srCount}
          hardReserves={raid.hardReserves}
          sameItemLimit={raid.allowDuplicateSr ? raid.srCount : 1}
          itemPickerOpen={itemPickerOpen}
          localPicker={!!targetUser}
        />
        <Button
          disabled={(raid.locked && !targetUser) || !selectedClass ||
            !selectedSpec ||
            !characterName ||
            (selectedItemIds && (selectedItemIds.length > raid.srCount)) ||
            !srChanged()}
          onClick={(selectedItemIds.length < raid.srCount)
            ? openConfirmSrsModal
            : submitSr}
        >
          {raid.locked && !targetUser ? "Raid is locked" : "Submit"}
        </Button>
      </Stack>
    </Paper>
  )
}
