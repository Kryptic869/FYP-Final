import { useDispatch, useSelector } from "react-redux";
import { RootState } from "../store/store";
import { setSelectedRepository, setSelectedBoard } from '../store/userSlice';
import { useEffect, useState } from "react";
import { Button, CircularProgress, Sheet, Stack, Typography } from "@mui/joy";
import { ListMapping, TrelloList } from "../components/ListMapping";
import { TopBar } from "../components/TopBar";
import SuccessModal from "../components/SuccessModal";
import { useNavigate, useSearchParams } from "react-router-dom";

const LinkingSetupPage = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();
    const user = useSelector((state: RootState) => state.user);
    // const selectedBoardId = user.selectedBoard?.id || '';
    const githubUserId = user.githubUser?.id || '';
    const trelloUserId = user.trelloUser?.id || '';

    const [searchParams] = useSearchParams();
    const projectId = searchParams.get('project-id');
    const initialBoard = searchParams.get('board-id');
    const [boardId, setBoardId] = useState<string | null>(initialBoard);

    const [mappings, setMappings] = useState<Record<string, string>>({});
    const [lists, setLists] = useState<TrelloList[]>([]);

    const [showSuccessModal, setShowSuccessModal] = useState(false);

    const backendURL = import.meta.env.VITE_BACKEND_URL; // Production URL
    // const backendURL = "http://127.0.0.1:5000"; // Local development URL

    useEffect(() => {
        document.title = "LinkLoop - Mapping Lists";

        if (!projectId) return;

        // Using local-storage
        fetch(`${backendURL}/linkloop/projects/${projectId}`)
            .then(r => r.json())
            .then(data => {
                setBoardId(data.board_id);
                navigate(`?board-id=${data.board_id}`, { replace: true });
                console.log("Board ID:", data.board_id);
            })
            .catch(console.error);

        console.log("Project ID from URL:", projectId);

    }, [projectId]);

    useEffect(() => {
        console.log("Selected Board ID:", boardId);

        if (projectId && !boardId) {
            return;
        }

        if (!boardId) {
            console.error("No board ID provided in the URL or found from project ID");
            return;
        }

        fetchLists(boardId);
        fetchMappings(boardId);

    }, [boardId]);

    const handleCloseAndReset = () => {
        setShowSuccessModal(false);
        dispatch(setSelectedRepository(undefined));
        dispatch(setSelectedBoard(undefined));
    };

    const fetchLists = async (boardId: string) => {
        try {
            const response = await fetch(`${backendURL}/linkloop/board/${boardId}/lists`);

            if (!response.ok) {
                throw new Error("Network response was not ok");
            }

            const data = await response.json();

            const mappedLists = data.map((list: any) => ({
                id: list.list_id,
                name: list.list_name,
            }));

            setLists(mappedLists);

        } catch (error) {
            console.error("Failed to fetch lists:", error);
        }
    };

    const fetchMappings = async (boardId: string) => {
        try {
            const response = await fetch(`${backendURL}/linkloop/board/${boardId}/mappings`, {
                headers: {
                    "github-user-id": githubUserId,
                    "trello-user-id": trelloUserId,
                },
            });

            if (!response.ok) throw new Error("Failed to fetch mappings");

            // Of type [{ list_id, status }, ...]
            const raw: Array<{ list_id: string; status: string }> = await response.json();
            console.log("Fetched mappings:", raw);

            // Converting to { [list_id]: status, ... }
            const data: Record<string, string> = {};
            raw.forEach(({ list_id, status }) => {
                data[list_id] = status;
            });

            setMappings((prev) => ({
                ...prev,
                ...data,
            }));
        }
        catch (error) {
            console.error("Failed to fetch mappings:", error);
        }
    };

    const handleMappingChange = (listId: string, status: string) => {
        setMappings((prev) => ({
            ...prev,
            [listId]: status,
        }));
    };

    const handleSave = async () => {
        try {
            const response = await fetch(`${backendURL}/linkloop/mappings`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "github-user-id": githubUserId,
                    "trello-user-id": trelloUserId,
                    "board-id": boardId || '',
                },
                body: JSON.stringify({
                    mappings: mappings,
                }),
            });

            if (!response.ok) {
                throw new Error("Failed to save mappings");
            }

            const data = await response.json();
            console.log("Mappings saved successfully:", data.message);

            setShowSuccessModal(true);
        }
        catch (error) {
            console.error("Failed to save mappings:", error);
        }
    }

    return (
        <Sheet>

            <TopBar />

            <Sheet
                sx={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    bgcolor: "neutral.100",
                    textAlign: "center",
                    px: 2,
                    pt: "calc(56px + 4rem)",
                    boxSizing: "border-box",
                    minHeight: "100vh",
                }}
            >
                <Typography level="h2" sx={{ mb: 2 }}>
                    Map Your Trello Lists
                </Typography>

                {
                    lists.length > 0 ? (
                        <>
                            <ListMapping
                                lists={lists}
                                mappings={mappings}
                                onMappingChange={handleMappingChange}
                                editable={true}
                            />
                            <Stack
                                direction="row"
                                spacing={2}
                                sx={{ mt: 4 }}
                            >
                                <Button
                                    variant="outlined"
                                    color="neutral"
                                    onClick={() => navigate(-1)}
                                >
                                    Back
                                </Button>
                                <Button
                                    onClick={handleSave}
                                    disabled={Object.keys(mappings).length === 0}
                                >
                                    Save Mappings
                                </Button>
                            </Stack>

                        </>
                    ) : (
                        <Stack
                            direction={"row"}
                            justifyContent="center"
                            alignItems="center"
                            gap={2}
                        >
                            <CircularProgress sx={{ margin: 'auto' }} />
                            <Typography>Loading lists...</Typography>
                        </Stack>

                    )
                }

                <SuccessModal
                    open={showSuccessModal}
                    onClose={() => {
                        handleCloseAndReset();
                        navigate('/');
                    }}
                    onGoHome={() => {
                        handleCloseAndReset();
                        navigate('/');
                    }}
                    onAddLink={() => {
                        handleCloseAndReset();
                        navigate('/select');
                    }}
                    onDashboard={() => {
                        handleCloseAndReset();
                        navigate('/dashboard');

                    }}
                />
            </Sheet>
        </Sheet >
    );
}

export default LinkingSetupPage;