import { FormControl, FormLabel, Input, Modal, ModalDialog, Select, Stack, Typography, Option, Button, ModalClose, Tooltip, Checkbox, CircularProgress } from "@mui/joy";
import { useState } from "react";
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import InfoOutlineIcon from '@mui/icons-material/InfoOutline';
import { Autocomplete } from "@mui/joy";
import { useEffect } from "react";
import { useSelector } from "react-redux";
import { RootState } from "../store/store";


type LicenseOption = {
    label: string;
    value: string;
};

interface CreateResourceModalProps {
    open: boolean;
    onClose: () => void;
    onSubmit: (data: {
        name: string;
        visibility: 'public' | 'private' | 'org';
        method?: 'scrum' | 'kanban';
        template?: 'default' | 'scrum' | 'kanban';
        description?: string;
        gitignore?: string;
        license?: string;
    }) => void;
    loading?: boolean;
    platform: 'github' | 'trello';
    step: 'initial' | 'final';
    setStep: (step: 'initial' | 'final') => void;
}


const CreateResourceModal: React.FC<CreateResourceModalProps> = ({ open, onClose, onSubmit, loading, platform, step, setStep }) => {

    const user = useSelector((state: RootState) => state.user);

    const [name, setName] = useState('');
    const [visibility, setVisibility] = useState<'public' | 'private' | 'org' | null>(null);
    const [description, setDescription] = useState('');
    const [error, setError] = useState<{ name?: string; visibility?: string }>({});

    const [selectedMethod, setSelectedMethod] = useState<'scrum' | 'kanban' | null>(null);
    const [selectedTemplate, setSelectedTemplate] = useState<'default' | 'scrum' | 'kanban' | null>(null);

    const [initialiseWithReadme, setInitialiseWithReadme] = useState(false);
    const [gitignoreOptions, setGitignoreOptions] = useState<string[]>([]);
    const [selectedGitignore, setSelectedGitignore] = useState<string | null>(null);
    const [licenseOptions, setLicenseOptions] = useState<LicenseOption[]>([]);
    const [selectedLicense, setSelectedLicense] = useState<LicenseOption | null>(null);

    const backendURL = import.meta.env.VITE_BACKEND_URL;
    // const frontendURL = import.meta.env.VITE_FRONTEND_URL;

    const githubUserId = user.githubUser?.id || '';

    useEffect(() => {
        // Fetch gitignore templates
        fetch(`${backendURL}/github/rest/gitignore`, {
            headers: {
                'Content-Type': 'application/json',
                'user-id': githubUserId,
            }
        })
            .then((response) => response.json())
            .then((data) => setGitignoreOptions(data))
            .catch((error) => console.error("Error fetching gitignore templates:", error));

        // Fetch license templates from GitHub API
        fetch(`${backendURL}/github/rest/licenses`, {
            headers: {
                'Content-Type': 'application/json',
                'user-id': githubUserId,
            }
        })
            .then((response) => response.json())
            .then((data) => {
                const formatted = data.map((license: any) => ({
                    label: license.name,
                    value: license.key
                }));
                setLicenseOptions(formatted);
            })
            .catch((error) => console.error("Error fetching licenses:", error));
    }, []);

    const handleNext = () => {
        const newError: { name?: string; visibility?: string; } = {};
        if (!name.trim()) {
            newError.name = 'Name is required';
        }

        if (!visibility) {
            newError.visibility = 'Visibility is required';
        }

        if (Object.keys(newError).length > 0) {
            setError(newError);
            return;
        }

        setError({});
        setStep('final');
    };

    const handleNextGitHubModalClose = () => {
        setStep('initial'); // Resets the step to initial for GitHub
        setName('');
        setVisibility(null);
        onClose();
        setDescription('');
        setInitialiseWithReadme(false);
        setSelectedGitignore(null);
        setSelectedLicense(null);
        setError({});
    }

    const handleNextTrelloModalClose = () => {
        setStep('initial'); // Resets the step to initial for Trello
        setName('');
        setVisibility(null);
        onClose();
        setSelectedMethod(null);
        setSelectedTemplate(null);
        setError({});
    };

    const handleMethodSelection = (method: 'scrum' | 'kanban') => {
        setSelectedMethod(method);
        console.log(`Method selected: ${method}`);
        // Add logic to handle method selection 
    };

    const handleTemplateSelection = (template: 'default' | 'scrum' | 'kanban') => {
        setSelectedTemplate(template);
        console.log(`Template selected: ${template}`);
        // Add logic to handle template selection 
    };


    return (
        <>
            {/* Modal for GitHub and Trello */}
            <Modal open={open} onClose={() => !loading && onClose()}>
                <ModalDialog >
                    <ModalClose variant="plain" onClick={onClose} />
                    <Typography level="h4" textAlign="center" mb={2}>
                        Create New {platform === 'github' ? 'GitHub Repository' : 'Trello Board'}
                    </Typography>
                    <Typography textAlign="center" mb={2}>
                        Please provide the required* details for the creation of a new {platform === 'github' ? 'GitHub repository' : 'Trello board'}.
                    </Typography>

                    <Stack spacing={2}>
                        <FormControl error={!!error.name}>
                            <FormLabel>Name*</FormLabel>
                            <Input
                                value={name}
                                onChange={(e) => setName(e.target.value)}
                                placeholder={platform === 'github' ? 'Enter new repository name' : 'Enter new board name'}
                            />
                            {error.name && <Typography color="danger" fontSize="sm">{error.name}</Typography>}
                        </FormControl>

                        <FormControl error={!!error.visibility}>
                            <FormLabel>Visibility*</FormLabel>
                            <Select
                                value={visibility}
                                placeholder={platform === 'github' ? 'Select repository visibility' : 'Select board visibility'}
                                onChange={(_e, newValue) => setVisibility(newValue as 'public' | 'private' | 'org')}
                            >
                                <Option value="public">Public</Option>
                                <Option value="private">Private</Option>
                                {platform === 'trello' &&
                                    <Option value="org">Workspace</Option>
                                }
                            </Select>
                            {error.visibility && <Typography color="danger" fontSize="sm">{error.visibility}</Typography>}
                        </FormControl>

                        <Button
                            onClick={handleNext}
                            endDecorator={<ArrowForwardIcon />}
                        >
                            Next
                        </Button>
                    </Stack>
                </ModalDialog>
            </Modal>


            {/* Modal for GitHub */}
            <Modal open={open && platform === 'github' && step === 'final'} onClose={() => !loading && handleNextGitHubModalClose()}>
                <ModalDialog sx={{ minHeight: '300px', minWidth: '400px' }}>
                    {loading ? (
                        <Stack alignItems="center" justifyContent="center" spacing={2} sx={{ minHeight: '300px' }}>
                            <CircularProgress size="lg" />
                            <Typography level="body-md">Creating GitHub repository...</Typography>
                        </Stack>
                    ) : (
                        <Stack>
                            <ModalClose variant="plain" onClick={handleNextGitHubModalClose} />
                            <Typography level="h4" textAlign="center" mb={2}>
                                GitHub Repository Name: <br />{name}
                            </Typography>
                            <Typography textAlign="center" mb={2} >
                                Initialise your repository with any the below options. Note that these are all optional.
                            </Typography>
                            <Stack spacing={2}>
                                <FormControl>
                                    <FormLabel>Description</FormLabel>
                                    <Input
                                        value={description}
                                        onChange={(e) => setDescription(e.target.value)}
                                        placeholder="Enter repository description"
                                    />
                                </FormControl>

                                <FormControl>
                                    <FormLabel>
                                        <Checkbox
                                            variant="outlined"
                                            checked={initialiseWithReadme}
                                            label="Initialise with README"
                                            onChange={(e) => setInitialiseWithReadme(e.target.checked)}
                                        />
                                    </FormLabel>
                                </FormControl>

                                <FormControl>
                                    <FormLabel>Add .gitignore</FormLabel>
                                    <Autocomplete
                                        options={gitignoreOptions}
                                        value={selectedGitignore}
                                        onChange={(_e, newValue) => setSelectedGitignore(newValue)}
                                        placeholder="Select or type a gitignore template"
                                    />
                                </FormControl>

                                <FormControl>
                                    <FormLabel>Choose a license</FormLabel>
                                    <Autocomplete<LicenseOption>
                                        options={licenseOptions}
                                        getOptionLabel={(option) => option.label}
                                        value={selectedLicense}
                                        onChange={(_e, newValue) => setSelectedLicense(newValue)}
                                        placeholder="Select or type a license"
                                    />
                                </FormControl>

                            </Stack>
                            <Stack sx={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', mt: 2 }}>
                                <Button startDecorator={<ArrowBackIcon />} onClick={() => setStep('initial')}>Back</Button>
                                <Button
                                    endDecorator={<ArrowForwardIcon />}
                                    onClick={() => {
                                        onSubmit({
                                            name,
                                            visibility: visibility!,
                                            description: description!,
                                            gitignore: selectedGitignore!,
                                            license: selectedLicense?.value,
                                        });
                                    }}
                                    disabled={loading}
                                >
                                    Finish
                                </Button>
                            </Stack>
                        </Stack>
                    )}
                </ModalDialog>
            </Modal>

            {/* Modal for Trello */}
            <Modal open={open && platform === 'trello' && step === 'final'} onClose={handleNextTrelloModalClose} >
                <ModalDialog sx={{ minHeight: '300px', minWidth: '400px' }}>
                    {loading ? (
                        <Stack alignItems="center" justifyContent="center" spacing={2} sx={{ minHeight: '300px' }}>
                            <CircularProgress size="lg" />
                            <Typography level="body-md">Creating Trello board...</Typography>
                        </Stack>
                    ) : (
                        <Stack>
                            <ModalClose variant="plain" onClick={handleNextTrelloModalClose} />
                            <Typography level="h4" textAlign="center" mb={2}>
                                Trello Board Name: <br />{name}
                            </Typography>
                            <Typography textAlign="center" mb={2} >
                                Select your preferred agile method.
                            </Typography>
                            {loading && <Typography level="body-sm">[Debug] Loading is TRUE</Typography>}

                            <Stack sx={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-around' }}>
                                <Tooltip title="Scrum is an agile framework for managing complex projects. It emphasizes teamwork, accountability, and iterative progress towards a well-defined goal.">
                                    <Button
                                        onClick={() => handleMethodSelection('scrum')}
                                        color={selectedMethod === 'kanban' ? 'neutral' : 'primary'}
                                        endDecorator={<InfoOutlineIcon fontSize="small" />}
                                    >
                                        Scrum
                                    </Button>
                                </Tooltip>

                                <Tooltip title="Kanban is a visual workflow management method that helps teams visualize their work, limit work-in-progress, and maximize efficiency. It focuses on continuous delivery without overloading the team.">
                                    <Button
                                        onClick={() => handleMethodSelection('kanban')}
                                        color={selectedMethod === 'scrum' ? 'neutral' : 'primary'}
                                        endDecorator={<InfoOutlineIcon fontSize="small" />}
                                    >
                                        Kanban
                                    </Button>
                                </Tooltip>
                            </Stack>

                            {selectedMethod && (
                                <>
                                    <Typography textAlign="center" m={2} >
                                        Select your template
                                    </Typography>
                                    <Stack sx={{ display: 'flex', flexDirection: 'row', gap: 2, justifyContent: 'space-between  ' }}>
                                        <Button
                                            onClick={() => handleTemplateSelection('default')}
                                            color={selectedTemplate === 'default' ? 'primary' : (selectedTemplate ? 'neutral' : 'primary')}
                                        >
                                            Default Trello Template
                                        </Button>
                                        <Button
                                            onClick={() => handleTemplateSelection(selectedMethod)}
                                            color={selectedTemplate === selectedMethod || !selectedTemplate ? 'primary' : 'neutral'}
                                        >
                                            {selectedMethod === 'scrum' ? 'Scrum Template' : 'Kanban Template'}
                                        </Button>
                                    </Stack>
                                </>
                            )}

                            <Stack sx={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', mt: 2 }}>
                                <Button startDecorator={<ArrowBackIcon />} onClick={() => setStep('initial')}>Back</Button>
                                <Button
                                    endDecorator={<ArrowForwardIcon />}
                                    onClick={() => {
                                        onSubmit({
                                            name,
                                            visibility: visibility!,
                                            method: selectedMethod!,
                                            template: selectedTemplate!
                                        });
                                    }}
                                    disabled={!selectedMethod || !selectedTemplate || loading}
                                >
                                    Finish
                                </Button>
                            </Stack>
                        </Stack>
                    )}
                </ModalDialog>
            </Modal >
        </>
    );
};

export default CreateResourceModal;