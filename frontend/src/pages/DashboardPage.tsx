import { Box, Button, CircularProgress, Sheet, Stack, Typography } from "@mui/joy";
import { TopBar } from "../components/TopBar";
import LinkedProjectCard, { LinkedProject } from "../components/LinkedProjectCard";
import { useSelector } from "react-redux";
import { RootState } from "../store/store";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";


export default function Dashboard() {
    const user = useSelector((state: RootState) => state.user);
    const githubUserId = user.githubUser?.id || '';
    const trelloUserId = user.trelloUser?.id || '';
    const githubLoggedIn = user.githubLoggedIn;
    const trelloLoggedIn = user.trelloLoggedIn;
    const [linkedProjects, setLinkedProjects] = useState<LinkedProject[]>([]);
    const [loading, setLoading] = useState<boolean>(true);

    const navigate = useNavigate();

    const backendURL = import.meta.env.VITE_BACKEND_URL; // Production URL
    // const backendURL = "http://127.0.0.1:5000"; // Local development URL

    useEffect(() => {
        document.title = "LinkLoop - Dashboard";

        if (!githubLoggedIn || !trelloLoggedIn) {
            console.error("User is not logged in to GitHub or Trello");
            navigate('/login');
            return;
        }

        const getProjects = async () => {
            setLoading(true);
            const projects = await fetchLinkedProjects();
            setLinkedProjects(projects);
            setLoading(false);
        };
        getProjects();
    }, [githubUserId, trelloUserId, githubLoggedIn, trelloLoggedIn]);

    const fetchLinkedProjects = async (): Promise<LinkedProject[]> => {
        try {

            const response = await fetch(`${backendURL}/linkloop/linked-projects`, {
                method: 'GET',
                headers: {
                    "Content-Type": "application/json",
                    "github-user-id": githubUserId,
                    "trello-user-id": trelloUserId,
                },
            });

            if (!response.ok) {
                throw new Error("Failed to fetch linked projects");
            }

            const data: LinkedProject[] = await response.json();
            return data;

        } catch (error) {
            console.error("We couldn’t load your projects. Please try again.", error);
            return [];
        }
    };

    return (
        <Sheet>
            {/* App Header */}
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
                    pb: 4,
                    boxSizing: "border-box",
                    minHeight: "100vh",
                }}
            >
                <Typography level="h2" sx={{ mb: 4 }}>
                    Dashboard
                </Typography>

                {/* Loading State */}
                {loading ? (
                    <Stack
                        direction={"row"}
                        justifyContent="center"
                        alignItems="center"
                        gap={2}
                    >
                        <CircularProgress sx={{ margin: 'auto' }} />
                        <Typography>Loading linked projects...</Typography>
                    </Stack>
                ) : (
                    <>
                        {/* Main Content */}
                        <Box
                            sx={{
                                display: 'flex',
                                flexWrap: 'wrap',
                                justifyContent: 'center',
                                alignItems: 'flex-start',
                                gap: 3,
                                mb: 4,
                                width: '100%',
                            }}
                        >
                            {linkedProjects.map(project => (
                                <LinkedProjectCard key={project.id} project={project} />
                            ))}
                        </Box>

                        {/* No Projects Message */}
                        {!loading && linkedProjects.length === 0 && (
                            <Stack alignItems="center" spacing={2} sx={{ mt: 2 }}>
                                <Typography level="title-lg">
                                    No linked projects yet
                                </Typography>

                                <Typography level="body-sm">
                                    Link your first project to sync GitHub and Trello.
                                </Typography>
                                <Button variant="outlined" onClick={() => navigate('/select')}>
                                    Link a project
                                </Button>
                            </Stack>
                        )}
                    </>
                )}
            </Sheet>
        </Sheet >
    );
}
