import { Option, Select, Sheet, Table, Typography } from "@mui/joy";
import React from "react";

export interface TrelloList {
    id: string;
    name: string;
}

interface ListMappingProps {
    lists: TrelloList[];
    mappings: Record<string, string>;
    onMappingChange: (listID: string, status: string) => void;
    editable?: boolean;
}

const statuses = ["Backlog", "To Do", "Doing", "In Review", "Done"];

export const ListMapping: React.FC<ListMappingProps> = ({
    lists,
    mappings,
    onMappingChange,
    editable = true,
}) => {
    return (
        <Sheet>
            <Typography
                level="body-lg"
                sx={{
                    bgcolor: "neutral.100",
                    p: 2,
                }}
            >
                Map your Trello lists to Linkloop statuses
            </Typography>

            <Table
                aria-label="List mapping table"
                sx={{ maxWidth: "80vh" }}
                borderAxis="bothBetween"
                variant="soft"
                size="lg"
            >
                <thead>
                    <tr>
                        <th>List Name</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
                    {lists.map((list) => (
                        <tr key={list.id}>
                            <td>{list.name}</td>
                            <td>
                                {editable ? (
                                    <Select
                                        placeholder="Select Status"
                                        value={mappings[list.id] || ""}
                                        onChange={(_e, value) => {
                                            if (value !== null) onMappingChange(list.id, value);
                                        }}
                                        sx={{
                                            width: 160,
                                            margin: "0 auto",
                                        }}
                                    >
                                        <Option value="">None</Option>
                                        {statuses.map((status) => (
                                            <Option key={status} value={status}>
                                                {status}
                                            </Option>
                                        ))}
                                    </Select>
                                ) : (
                                    <Typography level="body-md">
                                        {mappings[list.id] || "Not Mapped"}
                                    </Typography>
                                )}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </Table>
        </Sheet >
    );
};