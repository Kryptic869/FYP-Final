import { Button, Typography, Sheet, Box, Grid } from '@mui/joy';
import { TopBar } from '../components/TopBar';
import { useNavigate } from 'react-router-dom';
import { useEffect } from 'react';

export default function Landing() {

    useEffect(() => {
        const pingBackend = async () => {
            try {
                await fetch('https://fyp-h2cs.onrender.com/');
                console.log('Backend is running');
            } catch (error) {
                console.error('Failed to reach backend:', error);
            }
        };

        pingBackend();
    }, []);

    const navigate = useNavigate();

    return (
        <Box>
            {/* Header */}
            <TopBar />

            {/* Hero Section */}
            <Sheet
                sx={{
                    textAlign: 'center',
                    background: 'linear-gradient(45deg, #7f73c7ff, #ffffff)',
                    pt: "calc(56px + 4rem)",
                    boxSizing: "border-box",
                    pb: 3,

                }}
            >
                <Typography level="h1" fontSize="4rem" fontWeight="xl" mb={2}>
                    Seamless Integration<br />Between GitHub & Trello
                </Typography>
                <Typography level="body-md" fontSize="1.25rem" mb={4}>
                    Automate your workflow and eliminate tool switching with real-time,
                    two-way sync.
                </Typography>
                <Button size="lg" variant="solid" onClick={() => navigate('/login')}>
                    Get Started
                </Button>
            </Sheet>

            {/* Features Section */}
            <Box
                sx={{
                    py: 8,
                    px: 5,
                    background: 'linear-gradient(45deg, #ffffff, #cfdaffff)',
                    minHeight: "40vh",
                }}
            >
                <Grid container spacing={8}>
                    <Grid xs={6} md={4}>
                        <Box
                            sx={{
                                p: 3,
                                bgcolor: 'background.surface',
                                borderRadius: 'xl',
                                boxShadow: 'xl',
                            }}
                        >
                            <Typography level="h4" mb={1}>
                                Real-Time Sync
                            </Typography>
                            <Typography level="body-md">
                                Updates flow instantly between GitHub issues and Trello cards.
                            </Typography>
                        </Box>
                    </Grid>
                    <Grid xs={6} md={4}>
                        <Box
                            sx={{
                                p: 3,
                                bgcolor: 'background.surface',
                                borderRadius: 'xl',
                                boxShadow: 'xl',
                            }}
                        >
                            <Typography level="h4" mb={1}>
                                Custom Workflows
                            </Typography>
                            <Typography level="body-md">
                                Supporting Scrum and Kanban Agile methodologies for software development teams.
                            </Typography>
                        </Box>
                    </Grid>
                    <Grid xs={6} md={4}>
                        <Box
                            sx={{
                                p: 3,
                                bgcolor: 'background.surface',
                                borderRadius: 'xl',
                                boxShadow: 'xl',
                            }}
                        >
                            <Typography level="h4" mb={1}>
                                Easy Setup
                            </Typography>
                            <Typography level="body-md">
                                Connect your tools in just a few clicks. No coding required.
                            </Typography>
                        </Box>
                    </Grid>
                </Grid>
            </Box>
        </Box>
    );
}