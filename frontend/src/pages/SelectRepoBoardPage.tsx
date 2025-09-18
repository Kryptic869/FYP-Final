import { useEffect, useState } from 'react';
import SelectRepoBoard from '../components/SelectRepoBoard'; // import your UI component
import { useDispatch, useSelector } from 'react-redux';
import { RootState } from '../store/store';
import { setSelectedRepository, setSelectedBoard } from '../store/userSlice';
import CreateResourceModal from '../components/CreateResourceModal';
import { Sheet } from '@mui/joy';
import { TopBar } from '../components/TopBar';
import SuccessModal from '../components/SuccessModal';
import { useNavigate } from 'react-router-dom';

const RepoBoardSetupPage = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();

    const user = useSelector((state: RootState) => state.user);
    const selectedRepository = user.selectedRepository;
    const selectedBoard = user.selectedBoard;

    const githubUserId = user.githubUser?.id || '';
    const trelloUserId = user.trelloUser?.id || '';

    const [githubRepos, setGithubRepos] = useState<{ id: string; name: string; url: string }[]>([]);
    const [trelloBoards, setTrelloBoards] = useState<{ id: string; name: string; url: string }[]>([]);

    const [showGitHubModal, setShowGitHubModal] = useState(false);
    const [showTrelloModal, setShowTrelloModal] = useState(false);

    const [editingRepo, setEditingRepo] = useState(false);
    const [editingBoard, setEditingBoard] = useState(false);

    const [creatingRepo, setCreatingRepo] = useState(false);
    const [creatingBoard, setCreatingBoard] = useState(false);

    const [trelloModalStep, setTrelloModalStep] = useState<'initial' | 'final'>('initial');
    const [githubModalStep, setGithubModalStep] = useState<'initial' | 'final'>('initial');

    const [error, setError] = useState<string | null>(null);
    const [showSuccessModal, setShowSuccessModal] = useState(false);

    const [loadingNext, setLoadingNext] = useState(false);

    const backendURL = import.meta.env.VITE_BACKEND_URL; // Production URL
    // const backendURL = "http://127.0.0.1:5000"; // Local development URL
    // const frontendURL = import.meta.env.VITE_FRONTEND_URL;

    useEffect(() => {
        document.title = "LinkLoop - Select & Link";

        const fetchData = async () => {
            try {
                console.log(backendURL);
                setError(null);

                const [githubResponse, trelloResponse] = await Promise.all([
                    // Fetching GitHub Repositories
                    fetch(`${backendURL}/github/repos`, {
                        headers: {
                            'Content-Type': 'application/json',
                            'user-id': githubUserId,
                        },
                    }),

                    // Fetching Trello Boards
                    fetch(`${backendURL}/trello/boards`, {
                        headers: {
                            'Content-Type': 'application/json',
                            'user-id': trelloUserId,
                        },
                    }),
                ]);

                // Checking responses
                if (!githubResponse.ok) {
                    throw new Error(`Failed to fetch GitHub repos. Status: ${githubResponse.status}`);
                }
                if (!trelloResponse.ok) {
                    throw new Error(`Failed to fetch Trello boards. Status: ${trelloResponse.status}`);
                }

                const githubData = await githubResponse.json();
                const trelloData = await trelloResponse.json();

                const repos = githubData?.data?.viewer?.repositories?.nodes.map((repo: any) => ({
                    id: repo.id,
                    name: repo.name,
                    url: repo.url,
                }));
                setGithubRepos(repos);
                console.log("GitHub Repositories loaded successfully");

                const boards = trelloData.map((b: any) => ({
                    id: b.id,
                    name: b.name,
                    url: b.url,
                }));
                setTrelloBoards(boards);
                console.log("Trello Boards loaded successfully");

                console.log(user);
            } catch (error: any) {
                console.error('Error loading data:', error);
                setError(error.message || "An unexpected error occurred.");
            }
        };

        fetchData();
    }, []);

    const handleCloseAndReset = () => {
        setShowSuccessModal(false);
        handleRepoChange(undefined);
        handleBoardChange(undefined);
    };

    const handleRepoChange = (repoId?: string) => {
        const repo = githubRepos.find(r => r.id === repoId);
        if (repo) {
            dispatch(setSelectedRepository(repo));

            // Saving the selected repository to the database
            fetch(`${backendURL}/linkloop/repo`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'user-id': githubUserId,
                },
                body: JSON.stringify({
                    repo_id: repo.id,
                    repo_name: repo.name,
                    repo_url: repo.url,
                }),
            });
        }
        else {
            // If no repository is selected, clear the selected repository in the store
            dispatch(setSelectedRepository(undefined));
        }
    };

    const handleBoardChange = (boardId?: string) => {
        const board = trelloBoards.find(b => b.id === boardId);
        if (board) {
            dispatch(setSelectedBoard(board));

            // Saving the selected board to the database
            fetch(`${backendURL}/linkloop/board`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'user-id': trelloUserId,
                },
                body: JSON.stringify({
                    board_id: board.id,
                    board_name: board.name,
                    board_url: board.url,
                }),
            });
        }
        else {
            // If no board is selected, clear the selected board in the store
            dispatch(setSelectedBoard(undefined));
        }
    }

    const handleCreateNewRepo = () => {
        setShowGitHubModal(true);
        setGithubModalStep('initial');
    }

    const handleSubmitGitHub = async (
        { name, visibility, description, readme, gitignore, license }
            :
            {
                name: string,
                visibility: string,
                description?: string,
                readme?: boolean,
                gitignore?: string,
                license?: string,
            }
    ) => {
        const isRestApiRequired = readme || gitignore || license;

        const endpoint = isRestApiRequired ? `${backendURL}/github/rest/repo` : `${backendURL}/github/repo`;
        const payload = {
            name,
            visibility: isRestApiRequired ? visibility : visibility.toUpperCase(), // Lowercase for REST, Uppercase for GraphQL
            description,
            ...(isRestApiRequired && { readme, gitignore, license }),
        };

        setCreatingRepo(true);
        console.log("Creating GitHub repository with payload:", payload);

        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'user-id': githubUserId,
                },
                body: JSON.stringify(payload),
            });

            const data = await response.json();
            if (data.message === "GitHub repository created successfully") {
                const newRepo = {
                    id: data.repository.id,
                    name: data.repository.name,
                    url: data.repository.url,
                };

                setGithubRepos(prev => [...prev, newRepo]);
                dispatch(setSelectedRepository(newRepo));
                setShowGitHubModal(false);
                setEditingRepo(false);

                console.log("GitHub repository successfully created!")
            } else {
                console.error('Error creating GitHub repository:', data.error);
            }

            console.log("GitHub creation response:", data);
            console.log("Trying to add repo:", data.repo || data);

        } catch (error) {
            console.error('GitHub repository creation failed:', error);
            setError('Failed to create GitHub repository. Please try again.');

        } finally {
            setCreatingRepo(false);
        }
        console.log("GitHub creation process finished");
    };

    const handleCreateNewBoard = () => {
        setShowTrelloModal(true);
        setTrelloModalStep('initial');
    }

    const handleSubmitTrello = async (
        { name, visibility, method = '', template = '' }
            :
            {
                name: string,
                visibility: string,
                method?: string,
                template?: string
            }
    ) => {
        setCreatingBoard(true);
        console.log("Creating Trello board with payload:", { name, visibility, method, template });

        try {
            const response = await fetch(`${backendURL}/trello/board`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'user-id': trelloUserId,
                },
                body: JSON.stringify({ name, visibility, method, template }),
            });

            const data = await response.json();
            console.log(response)
            console.log(data)

            if (data.message === "Trello board created successfully") {
                const newBoard = {
                    id: data.details.id,
                    name: data.details.name,
                    url: data.details.url,
                };

                setTrelloBoards(prev => [...prev, newBoard]);
                dispatch(setSelectedBoard(newBoard));
                setShowTrelloModal(false);
                setEditingBoard(false);

                console.log("Trello board successfully created")
            } else {
                console.error('Error creating Trello board:', data.error);
            }

            console.log("Trello creation response:", data);

        } catch (error) {
            console.error('Trello board creation failed:', error);
            setError('Failed to create Trello board. Please try again.');

        } finally {
            setCreatingBoard(false);
        }
    }

    const handleBack = () => {
        dispatch(setSelectedRepository(undefined));
        dispatch(setSelectedBoard(undefined));
        navigate("/login");
    };

    const handleNext = async () => {
        if (!selectedRepository || !selectedBoard) {
            setError('Please select a repository and a board before proceeding.');
            return;
        }

        setError(null);
        setLoadingNext(true);

        const boardId = selectedBoard.id;
        const boardName = selectedBoard.name;
        const repoId = selectedRepository.id;
        const repoName = selectedRepository.name;
        const repoOwner = user.githubUser?.username;

        let trelloWebhook: boolean = false;
        let githubWebhook: boolean = false;

        try {
            const trelloWebhookResponse = await fetch(`${backendURL}/trello/webhook`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'user-id': trelloUserId,
                },
                body: JSON.stringify({
                    board_id: boardId,
                }),
            });
            const trelloWebhookData = await trelloWebhookResponse.json();
            console.log("Trello webhook response:", trelloWebhookData);

            if (trelloWebhookData.message === "Trello webhook created successfully") {
                trelloWebhook = true;
            }
            else if (trelloWebhookData.message === "Webhook already exists for this board") {
                trelloWebhook = true;
            }
            else {
                console.error("Failed to create Trello webhook:", trelloWebhookData);
                throw new Error("Failed to create Trello webhook. Please try again.");
            }

            const githubWebhookResponse = await fetch(`${backendURL}/github/rest/webhook`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'user-id': githubUserId,
                },
                body: JSON.stringify({
                    repo_name: repoName,
                    repo_owner: repoOwner,
                    repo_id: repoId,
                }),
            });
            const githubWebhookData = await githubWebhookResponse.json();
            console.log("GitHub webhook response:", githubWebhookData);

            if (githubWebhookData.message === "GitHub webhook created successfully") {
                githubWebhook = true;
            }
            else if (githubWebhookData.message === "Webhook already exists for this repository") {
                githubWebhook = true;
            }
            else {
                console.error("Failed to create GitHub webhook:", githubWebhookData);
                throw new Error("Failed to create GitHub webhook. Please try again.");
            }

            const linkUserResponse = await fetch(`${backendURL}/linkloop/link_users`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    github_user_id: githubUserId,
                    trello_user_id: trelloUserId,
                }),
            });
            const linkUserData = await linkUserResponse.json();
            console.log("Linking user response:", linkUserData);

            if (!linkUserResponse.ok) {
                console.error("Failed to link user accounts:", linkUserData);
                throw new Error("Failed to link user accounts. Please try again.");
            }

            const linkProjectResponse = await fetch(`${backendURL}/linkloop/link`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'github-user-id': githubUserId,
                    'trello-user-id': trelloUserId,
                },
                body: JSON.stringify({
                    repo_id: repoId,
                    board_id: boardId,
                }),
            });
            const linkProjectData = await linkProjectResponse.json();
            console.log("Linking project response:", linkProjectData);

            if (!linkProjectResponse.ok) {
                console.error("Failed to link projects:", linkProjectData);
                throw new Error("Failed to link projects. Please try again.");
            }

            const projectMessages = Array.isArray(linkProjectData.message)
                ? linkProjectData.message.filter(Boolean)
                : [linkProjectData.message];

            // 1. Already linked → Success modal
            // If the user and the project are already linked, no need to link statuses with lists or guess the mappings
            // Both repository and board have successful webhooks
            // Proceeding to success page and skipping the list status mapping step
            if (
                linkUserData.message === "Linked user already exists." &&
                projectMessages.includes("Linked project already exists.") &&
                trelloWebhook && githubWebhook
            ) {
                console.log("Projects already have webhooks. Users and project already linked. Proceeding to success page.");
                setShowSuccessModal(true);
                return;
            }

            // 2. Trello board already linked to another GitHub repo → error
            else if (projectMessages.includes("Trello board is already linked.")) {
                console.error("This Trello board is already linked to another project. Please check your dashboard.");
                setError(`The Trello board '${boardName}' is already linked to another repository. \nGo to the dashboard to view link.`);
                return;
            }

            // 3. GitHub repo already linked to another Trello board → error
            else if (projectMessages.includes("GitHub repo is already linked.")) {
                console.error("This GitHub repo is already linked to another project. Please check your dashboard.");
                setError(`The GitHub repository '${repoName}' is already linked to another board. \nGo to the dashboard to view link.`);
                return;
            }

            const guessResponse = await fetch(`${backendURL}/linkloop/board/${boardId}/guess-mappings`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'github-user-id': githubUserId,
                    'trello-user-id': trelloUserId,
                },
            });

            const guessData = await guessResponse.json();
            console.log("Guessing response:", guessData);

            if (!guessResponse.ok) {
                console.error("Failed to guess list-status mappings:", guessData);
                throw new Error("Failed to guess list-status mappings. Please try again.");
            }

            // 4. Brand new links → navigate to /linking page
            // Creating a new user link and a new link between repository and board for the first time
            // Both repository and board have webhooks
            // Proceeding to success page
            if (
                linkUserData.message === "Linked user information saved successfully." &&
                projectMessages.includes("Linked project information saved successfully.") &&
                guessData.message === "Guessed mappings saved successfully" &&
                trelloWebhook && githubWebhook
            ) {
                console.log("New users linked successfully. New repo and Board link saved. Mappings guessed successfully. Proceeding to next step.");
                navigate("/linking?board-id=" + boardId);
            }

            // 5. User existed, project just linked now → navigate to /linking page
            // If the user is already linked and the project link was created successfully for the first time;
            // Both repository and board have webhooks
            // Proceeding to the next step
            else if (
                linkUserData.message === "Linked user already exists." &&
                projectMessages.includes("Linked project information saved successfully.") &&
                guessData.message === "Guessed mappings saved successfully" &&
                trelloWebhook && githubWebhook
            ) {
                console.log("Users already linked. New repo and Board link saved. Mappings guessed successfully. Proceeding to next step.");
                navigate("/linking?board-id=" + boardId);
            }

            // Else, show all outputs to the user
            else {
                const errorMessage = `
                    Error linking users:
                    Trello Webhook: ${trelloWebhookData?.message || 'No message in Trello webhook data'}
                    GitHub Webhook: ${githubWebhookData?.message || 'No message in GitHub webhook data'}
                    Link User: ${linkUserData?.message || 'No message in link user data'}
                    Link Project: ${linkProjectData?.message || 'No message in link project data'}
                    Guess Mappings: ${guessData?.message || 'No message in guess data'}
                `;
                console.error(errorMessage);
                throw new Error(errorMessage);
            }

        } catch (error) {
            console.error('Network error linking users:', error);
            setError(`Failed to link users. Please try again.\n${error}`);
        } finally {
            setLoadingNext(false);
        }

        console.log('Next with:', selectedRepository, selectedBoard);
    };

    return (
        <Sheet>

            {/* App Header */}
            <TopBar />

            <SelectRepoBoard
                githubRepos={githubRepos}
                trelloBoards={trelloBoards}
                selectedRepo={selectedRepository}
                selectedBoard={selectedBoard}
                onRepoChange={(repo) => handleRepoChange(repo?.id)}
                onBoardChange={(board) => handleBoardChange(board?.id)}
                onCreateNewRepo={handleCreateNewRepo}
                onCreateNewBoard={handleCreateNewBoard}
                onBack={handleBack}
                onNext={handleNext}
                editingRepo={editingRepo}
                setEditingRepo={setEditingRepo}
                editingBoard={editingBoard}
                setEditingBoard={setEditingBoard}
                error={error}
                setError={setError}
                loadingNext={loadingNext}
            />

            {/* Modals */}
            <CreateResourceModal
                open={showGitHubModal}
                onClose={() => {
                    setShowGitHubModal(false);
                    setGithubModalStep('initial');
                }}
                onSubmit={handleSubmitGitHub}
                loading={creatingRepo}
                platform="github"
                step={githubModalStep}
                setStep={setGithubModalStep}
            />

            <CreateResourceModal
                open={showTrelloModal}
                onClose={() => {
                    setShowTrelloModal(false);
                    setTrelloModalStep('initial');
                }}
                onSubmit={handleSubmitTrello}
                loading={creatingBoard}
                platform="trello"
                step={trelloModalStep}
                setStep={setTrelloModalStep}
            />

            {/* Success Modal */}
            <SuccessModal
                open={showSuccessModal}
                onClose={() => {
                    handleCloseAndReset();
                    navigate("/");
                }}
                onGoHome={() => {
                    handleCloseAndReset();
                    // Redirect to the home page
                    navigate("/");
                }}
                onAddLink={() => {
                    handleCloseAndReset();
                    // Redirect to the linking setup page
                    navigate("/select");
                }}
                onDashboard={() => {
                    handleCloseAndReset();
                    // Redirect to the dashboard
                    navigate("/dashboard");
                }}
            />
        </Sheet>
    );
};

export default RepoBoardSetupPage;
